// The unread count behind the bell. Polled every 30 seconds (TBD-3) while the tab is visible,
// refreshed when the tab comes back into view and when the screen changes, so the badge
// follows the user's own actions too. A failed poll keeps the last count: the bell is a hint.

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import { api } from '../lib/api'
import { UnreadContext } from './context'

const POLL_MS = 30_000

export function UnreadProvider({ children }: { children: ReactNode }) {
  const [count, setCount] = useState<number | null>(null)
  const { pathname } = useLocation()
  // Answers can come back out of order; only the newest request may set the count.
  const seq = useRef(0)

  const refresh = useCallback(() => {
    if (document.hidden) return
    const mine = ++seq.current
    api
      .unreadCount()
      .then((r) => mine === seq.current && setCount(r.unread))
      .catch(() => {})
  }, [])

  const set = useCallback((n: number) => {
    seq.current++ // drop any poll still in flight
    setCount(n)
  }, [])

  useEffect(() => {
    const timer = window.setInterval(refresh, POLL_MS)
    const onVisible = () => !document.hidden && refresh()
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [refresh])

  useEffect(refresh, [pathname, refresh])

  const value = useMemo(() => ({ count, refresh, set }), [count, refresh, set])
  return <UnreadContext value={value}>{children}</UnreadContext>
}
