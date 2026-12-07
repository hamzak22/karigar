import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'
import { useAuth } from './useAuth'

function Splash() {
  return (
    <div className="grid min-h-dvh place-items-center bg-page" role="status" aria-live="polite">
      <span className="text-sm text-fg-3">Loading</span>
    </div>
  )
}

/** Signed-in screens. Guests go to /login and come back afterwards. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <Splash />
  if (status === 'guest') return <Navigate to="/login" replace state={{ from: location }} />
  return children
}

/** Login and registration: a signed-in user has no reason to see them. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  if (status === 'loading') return <Splash />
  if (status === 'authenticated') return <Navigate to="/" replace />
  return children
}
