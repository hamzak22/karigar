import { Bell, CheckCheck } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { useToast } from '../components/Toast'
import { Button, EmptyState, ErrorState, ListSkeleton, PageHeader, ShowMore, Tabs } from '../components/ui'
import { api, errorMessage } from '../lib/api'
import { ago } from '../lib/format'
import { usePaged } from '../lib/hooks'
import type { Notification } from '../lib/types'
import { linkFor, NOTIFICATION_ICONS, sideFor } from '../notifications/meta'
import { useUnread } from '../notifications/useUnread'

type View = 'all' | 'unread'

const TABS: { value: View; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'unread', label: 'Unread' },
]

function NotificationRow({ n, onOpen }: { n: Notification; onOpen: (n: Notification) => void }) {
  const Icon = NOTIFICATION_ICONS[n.type] ?? Bell
  return (
    <li>
      <button
        type="button"
        onClick={() => onOpen(n)}
        className={`flex w-full items-start gap-3 px-4 py-4 text-left outline-none transition-colors duration-150 hover:bg-page focus-visible:bg-page focus-visible:ring-3 focus-visible:ring-accent/35 focus-visible:ring-inset active:bg-raised sm:px-6 ${
          n.is_read ? '' : 'bg-accent-soft/40'
        }`}
      >
        <span
          className={`grid size-10 shrink-0 place-items-center rounded-full ${
            n.is_read ? 'bg-raised text-fg-2' : 'bg-accent-soft text-accent'
          }`}
        >
          <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
        </span>
        <span className="min-w-0 flex-1">
          <span className={`block text-control wrap-break-word ${n.is_read ? 'text-fg-2' : 'font-semibold text-fg'}`}>
            {n.message}
          </span>
          <span className="mt-1 block text-caption text-fg-3">{ago(n.created_at)}</span>
        </span>
        {!n.is_read && (
          <span className="mt-2 size-2.5 shrink-0 rounded-full bg-accent">
            <span className="sr-only">Unread</span>
          </span>
        )}
      </button>
    </li>
  )
}

export default function Notifications() {
  const { user, setSide } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const unread = useUnread()
  const [params, setParams] = useSearchParams()
  const view: View = params.get('view') === 'unread' ? 'unread' : 'all'
  const list = usePaged((page) => api.notifications(page, view === 'unread'), [view])
  const [markingAll, setMarkingAll] = useState(false)

  const pick = (v: View) => {
    if (v === 'unread') params.set('view', 'unread')
    else params.delete('view')
    setParams(params, { replace: true })
  }

  async function open(n: Notification) {
    if (!n.is_read) {
      // Fire and forget: opening the thing matters more than the badge.
      api
        .markRead(n.notification_id)
        .then(unread.refresh)
        .catch(() => {})
    }
    const to = user ? linkFor(n, user.user_id) : null
    if (!to) {
      if (!n.is_read) list.reload()
      return
    }
    const side = sideFor(n)
    if (side && (side === 'CUSTOMER' || user?.is_worker)) setSide(side)
    navigate(to)
  }

  async function markAll() {
    setMarkingAll(true)
    try {
      await api.markAllRead()
      unread.set(0)
      list.reload()
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setMarkingAll(false)
    }
  }

  const hasUnread = (unread.count ?? 0) > 0

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="Notifications"
        action={
          hasUnread && (
            <Button variant="ghost" size="sm" icon={CheckCheck} busy={markingAll} onClick={markAll}>
              Mark all read
            </Button>
          )
        }
      />
      <Tabs label="Show" options={TABS} value={view} onChange={pick} />

      {list.loading ? (
        <ListSkeleton />
      ) : list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : list.items.length === 0 ? (
        <EmptyState
          icon={Bell}
          title={view === 'unread' ? 'You’re all caught up' : 'No notifications yet'}
          body="New bids, requests and booking updates will show up here"
        />
      ) : (
        <>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
            {list.items.map((n) => (
              <NotificationRow key={n.notification_id} n={n} onOpen={open} />
            ))}
          </ul>
          <ShowMore hasMore={list.hasMore} busy={list.loadingMore} error={list.moreError} onClick={list.loadMore} />
        </>
      )}
    </div>
  )
}
