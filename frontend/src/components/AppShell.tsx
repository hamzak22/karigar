import {
  Bell,
  Bookmark,
  CalendarCheck,
  ClipboardList,
  HandCoins,
  IdCard,
  Inbox,
  Plus,
  Search,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, type ReactNode } from 'react'
import { Link, Navigate, Outlet, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { L, type Label } from '../i18n/labels'
import type { Role } from '../lib/types'
import { UnreadProvider } from '../notifications/UnreadProvider'
import { useUnread } from '../notifications/useUnread'
import { Wordmark } from './AuthLayout'
import { Avatar } from './ui'

interface Tab {
  to: string
  label: string
  /** The worker tabs carry Roman Urdu too. */
  ur?: string
  icon: LucideIcon
  /** Whether a path belongs to this tab. */
  match: (path: string) => boolean
}

const startsWith = (prefix: string) => (p: string) => p === prefix || p.startsWith(`${prefix}/`)

const worker = ({ en, ur }: Label) => ({ label: en, ur })

const TABS: Record<Role, Tab[]> = {
  CUSTOMER: [
    { to: '/jobs', label: 'My jobs', icon: ClipboardList, match: (p) => startsWith('/jobs')(p) && p !== '/jobs/new' },
    { to: '/jobs/new', label: 'Post job', icon: Plus, match: (p) => p === '/jobs/new' },
    { to: '/workers', label: 'Find workers', icon: Search, match: startsWith('/workers') },
    { to: '/bookings', label: 'Bookings', icon: CalendarCheck, match: startsWith('/bookings') },
  ],
  WORKER: [
    { to: '/feed', ...worker(L.tabFeed), icon: Inbox, match: (p) => startsWith('/feed')(p) || startsWith('/jobs')(p) },
    { to: '/bids', ...worker(L.tabBids), icon: HandCoins, match: startsWith('/bids') },
    { to: '/saved', ...worker(L.tabSaved), icon: Bookmark, match: startsWith('/saved') },
    { to: '/bookings', ...worker(L.tabBookings), icon: CalendarCheck, match: startsWith('/bookings') },
    { to: '/profile', ...worker(L.tabProfile), icon: IdCard, match: startsWith('/profile') },
  ],
}

export const HOME: Record<Role, string> = { CUSTOMER: '/jobs', WORKER: '/feed' }

/** The Hire / Work switch, for accounts with worker mode on. */
function SideSwitch() {
  const { side, setSide } = useAuth()
  const navigate = useNavigate()
  const pick = (next: Role) => {
    if (next === side) return
    setSide(next)
    navigate(HOME[next])
  }
  return (
    <div role="radiogroup" aria-label="Mode" className="flex rounded-full border border-line bg-raised p-0.5">
      {(['CUSTOMER', 'WORKER'] as const).map((r) => {
        const on = side === r
        return (
          <button
            key={r}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => pick(r)}
            className={`h-11 rounded-full px-4 text-sm font-semibold outline-none transition-[background-color,color] duration-150 focus-visible:ring-2 focus-visible:ring-accent ${
              on ? 'bg-accent text-white' : 'text-fg-2 hover:text-fg'
            }`}
          >
            {r === 'CUSTOMER' ? 'Hire' : 'Work'}
          </button>
        )
      })}
    </div>
  )
}

/** The bell: opens the notifications, with the unread count (REQ-NTF-4). */
function NotificationBell() {
  const { count } = useUnread()
  const { pathname } = useLocation()
  const on = pathname === '/notifications'
  const n = count ?? 0
  return (
    <Link
      to="/notifications"
      aria-label={n ? `Notifications, ${n} unread` : 'Notifications'}
      aria-current={on ? 'page' : undefined}
      className={`relative grid size-11 shrink-0 place-items-center rounded-full outline-none transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-accent ${
        on ? 'bg-accent-soft text-accent' : 'text-fg-2 hover:bg-raised hover:text-fg'
      }`}
    >
      <Bell size={22} strokeWidth={on ? 2.25 : 1.75} aria-hidden="true" />
      {n > 0 && (
        <span
          aria-hidden="true"
          className="absolute -top-0.5 -right-0.5 grid h-5 min-w-5 place-items-center rounded-full border-2 border-card bg-negative px-1 text-[0.6875rem] leading-none font-bold text-white tabular-nums"
        >
          {n > 99 ? '99+' : n}
        </span>
      )}
    </Link>
  )
}

export function AppShell() {
  return (
    <UnreadProvider>
      <Shell />
    </UnreadProvider>
  )
}

function Shell() {
  const { user, side } = useAuth()
  const { pathname } = useLocation()
  if (!user) return null
  const tabs = TABS[side]
  const onAccount = pathname === '/account'

  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-30 border-b border-line bg-card pt-[env(safe-area-inset-top)]">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4 sm:px-6">
          <Link to="/" className="flex h-11 items-center rounded outline-none focus-visible:ring-2 focus-visible:ring-accent">
            <Wordmark />
          </Link>

          <nav aria-label="Main" className="ml-6 hidden h-full items-stretch gap-2 md:flex">
            {tabs.map((t) => {
              const on = t.match(pathname)
              return (
                <Link
                  key={t.to}
                  to={t.to}
                  aria-current={on ? 'page' : undefined}
                  className={`relative flex items-center px-3 text-control outline-none transition-colors duration-150 focus-visible:bg-accent-soft ${
                    on ? 'font-semibold text-fg' : 'font-medium text-fg-2 hover:text-accent'
                  }`}
                >
                  <span className="text-center leading-tight">
                    {t.label}
                    {t.ur && (
                      <>
                        {' '}
                        <span lang="ur-Latn" className="block text-caption font-medium text-fg-2">
                          {t.ur}
                        </span>
                      </>
                    )}
                  </span>
                  <span
                    aria-hidden="true"
                    className={`absolute inset-x-3 bottom-0 h-[3px] rounded-t-full ${on ? 'bg-accent' : 'bg-transparent'}`}
                  />
                </Link>
              )
            })}
          </nav>

          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            {user.is_worker && <SideSwitch />}
            <NotificationBell />
            <Link
              to="/account"
              aria-current={onAccount ? 'page' : undefined}
              className={`grid size-11 shrink-0 place-items-center rounded-full outline-none transition-shadow duration-150 focus-visible:ring-2 focus-visible:ring-accent ${
                onAccount ? 'ring-2 ring-accent' : 'hover:ring-2 hover:ring-line'
              }`}
            >
              <Avatar name={user.full_name} size="sm" />
              <span className="sr-only">Account</span>
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 pt-6 pb-[calc(8rem+env(safe-area-inset-bottom))] sm:px-6 md:pt-10 md:pb-16">
        <Outlet />
      </main>

      {/* Phones: the tabs sit at the bottom, within thumb reach. */}
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-card pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgb(27_29_38/0.06)] md:hidden"
      >
        <ul className="flex">
          {tabs.map((t) => {
            const on = t.match(pathname)
            return (
              <li key={t.to} className="flex-1">
                <Link
                  to={t.to}
                  aria-current={on ? 'page' : undefined}
                  className={`flex ${t.ur ? 'h-[84px]' : 'h-[68px]'} flex-col items-center justify-center gap-1 text-center text-xs font-semibold outline-none transition-colors duration-150 focus-visible:bg-raised ${
                    on ? 'text-accent-ink' : 'text-fg-3'
                  }`}
                >
                  <span
                    className={`grid h-8 w-14 place-items-center rounded-full transition-colors duration-150 ${
                      on ? 'bg-accent-soft' : ''
                    }`}
                  >
                    <t.icon size={22} strokeWidth={on ? 2.25 : 1.75} aria-hidden="true" />
                  </span>
                  <span>
                    {t.label}
                    {t.ur && (
                      <>
                        {' '}
                        <span lang="ur-Latn" className="block whitespace-nowrap">
                          {t.ur}
                        </span>
                      </>
                    )}
                  </span>
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>
    </div>
  )
}

/** Sends `/` to the home screen of the side on show (REQ-AUTH-10). */
export function SideHome() {
  const { side } = useAuth()
  return <Navigate to={HOME[side]} replace />
}

/** Worker screens. Without worker mode, the account page offers to turn it on. */
export function RequireWorker({ children }: { children: ReactNode }) {
  const { user, side, setSide } = useAuth()
  const worker = Boolean(user?.is_worker)
  // Opening a worker screen from a link switches the tabs to the Work side.
  useEffect(() => {
    if (worker && side !== 'WORKER') setSide('WORKER')
  }, [worker, side, setSide])
  if (!worker) return <Navigate to="/account" replace />
  return children
}
