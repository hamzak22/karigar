// Session state. The API is stateless (24-hour bearer token, no refresh: TBD-8), so the
// session lives in localStorage and logout is purely client-side (REQ-AUTH-11).

import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, setToken, setUnauthorizedHandler } from '../lib/api'
import type { AuthOut, Role, User } from '../lib/types'
import { AuthContext, type AuthStatus, type AuthValue } from './context'

const STORAGE_KEY = 'karigar.session'
const SIDE_KEY = 'karigar.side'

interface StoredSession {
  token: string
  expiresAt: string
}

function readSession(): StoredSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const s = JSON.parse(raw) as StoredSession
    if (!s.token || new Date(s.expiresAt).getTime() <= Date.now()) {
      localStorage.removeItem(STORAGE_KEY)
      return null
    }
    return s
  } catch {
    localStorage.removeItem(STORAGE_KEY)
    return null
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  // With no stored session there is nothing to check: start as a guest straight away.
  const [status, setStatus] = useState<AuthStatus>(() => (readSession() ? 'loading' : 'guest'))
  const [user, setUser] = useState<User | null>(null)
  // The side last chosen on this device; without one, the side picked at sign-up.
  const [chosenSide, setChosenSide] = useState<Role | null>(
    () => (localStorage.getItem(SIDE_KEY) as Role | null) ?? null,
  )
  const side: Role = user?.is_worker ? (chosenSide ?? user.registered_as) : 'CUSTOMER'

  const setSide = useCallback((next: Role) => {
    localStorage.setItem(SIDE_KEY, next)
    setChosenSide(next)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY)
    localStorage.removeItem(SIDE_KEY)
    setChosenSide(null)
    setToken(null)
    setUser(null)
    setStatus('guest')
  }, [])

  const start = useCallback((auth: AuthOut) => {
    const session: StoredSession = { token: auth.access_token, expiresAt: auth.expires_at }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
    setToken(auth.access_token)
    setUser(auth.user)
    setStatus('authenticated')
    return auth.user
  }, [])

  // Restore the session on reload: a stored token is checked against /auth/me.
  useEffect(() => {
    setUnauthorizedHandler(logout)
    const session = readSession()
    if (!session) return () => setUnauthorizedHandler(null)
    setToken(session.token)
    let cancelled = false
    api
      .me()
      .then((me) => {
        if (cancelled) return
        setUser(me)
        setStatus('authenticated')
      })
      .catch(() => {
        // A 401 has already logged out via the handler. Any other failure (backend down)
        // also lands on the login screen rather than a broken signed-in shell.
        if (!cancelled) logout()
      })
    return () => {
      cancelled = true
      setUnauthorizedHandler(null)
    }
  }, [logout])

  // Drop the session the moment the token expires, even if the tab stays open.
  useEffect(() => {
    if (status !== 'authenticated') return
    const expiresAt = readSession()?.expiresAt
    const ms = expiresAt ? Math.max(0, new Date(expiresAt).getTime() - Date.now()) : 0
    const timer = window.setTimeout(logout, Math.min(ms, 2 ** 31 - 1))
    return () => window.clearTimeout(timer)
  }, [status, logout])

  const value = useMemo<AuthValue>(
    () => ({
      status,
      user,
      side,
      setSide,
      login: async (data) => start(await api.login(data)),
      register: async (data) => start(await api.register(data)),
      enableWorker: async () => start(await api.enableWorkerMode()),
      setUser,
      logout,
    }),
    [status, user, side, setSide, start, logout],
  )

  return <AuthContext value={value}>{children}</AuthContext>
}
