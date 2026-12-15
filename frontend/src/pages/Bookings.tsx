import { CalendarCheck, MapPin } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import {
  Avatar,
  Badge,
  CategoryPill,
  EmptyState,
  ErrorState,
  ListSkeleton,
  PageHeader,
  Row,
  RowList,
  RowTitle,
  ShowMore,
  Tabs,
} from '../components/ui'
import { both, L, type Label } from '../i18n/labels'
import { api } from '../lib/api'
import { ago, BOOKING_LABEL, BOOKING_STATUS, money } from '../lib/format'
import { usePaged } from '../lib/hooks'
import type { BookingStatus } from '../lib/types'

const TABS: { value: BookingStatus | ''; label: Label }[] = [
  { value: '', label: L.all },
  { value: 'SCHEDULED', label: L.scheduled },
  { value: 'IN_PROGRESS', label: L.inProgress },
  { value: 'AWAITING_CONFIRMATION', label: L.toConfirm },
  { value: 'COMPLETED', label: L.completed },
  { value: 'CANCELLED', label: L.cancelled },
]

export default function Bookings() {
  // Each side sees its own bookings: the ones you hired for, or the ones you work on.
  const { side } = useAuth()
  // Roman Urdu only when working.
  const text = (label: Label) => (side === 'WORKER' ? both(label) : label.en)
  const [params, setParams] = useSearchParams()
  const status = (params.get('status') ?? '') as BookingStatus | ''
  const bookings = usePaged((page) => api.bookings(page, side, status || undefined), [side, status])

  const pick = (s: BookingStatus | '') => {
    if (s) params.set('status', s)
    else params.delete('status')
    setParams(params, { replace: true })
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={L.bookingsTitle.en} ur={side === 'WORKER' ? L.bookingsTitle.ur : undefined} />
      <Tabs label="Status" options={TABS.map((t) => ({ value: t.value, label: text(t.label) }))} value={status} onChange={pick} />

      {bookings.loading ? (
        <ListSkeleton />
      ) : bookings.error ? (
        <ErrorState error={bookings.error} onRetry={bookings.reload} />
      ) : bookings.items.length === 0 ? (
        <EmptyState
          icon={CalendarCheck}
          title={text(status ? L.nothingHere : L.noBookings)}
          body={
            status
              ? undefined
              : side === 'CUSTOMER'
                ? 'Accept a bid on one of your jobs to book a worker'
                : both(L.noBookingsBody)
          }
        />
      ) : (
        <>
          <RowList>
            {bookings.items.map((b) => {
              const [, tone] = BOOKING_STATUS[b.status]
              const other = b.my_role === 'CUSTOMER' ? b.worker : b.customer
              return (
                <Row key={b.booking_id} to={`/bookings/${b.booking_id}`}>
                  <div className="flex items-center justify-between gap-3">
                    <p className="text-caption text-fg-3">Booked {ago(b.created_at)}</p>
                    {b.can_review ? <Badge tone="wait">Leave a review</Badge> : <Badge tone={tone}>{text(BOOKING_LABEL[b.status])}</Badge>}
                  </div>
                  <div className="mt-1.5">
                    <RowTitle>{b.job.title}</RowTitle>
                  </div>
                  <div className="mt-3 flex items-center gap-3">
                    <Avatar name={other.full_name} size="sm" />
                    <div className="min-w-0">
                      <p className="truncate text-control font-semibold">{other.full_name}</p>
                      <p className="text-caption text-fg-3">{b.my_role === 'CUSTOMER' ? 'Worker' : 'Customer'}</p>
                    </div>
                    <p className="ml-auto text-control font-semibold tabular-nums">{money(b.agreed_price, b.fee_type)}</p>
                  </div>
                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
                    <CategoryPill category={b.job.category} />
                    <span className="inline-flex items-center gap-1 text-caption text-fg-2">
                      <MapPin size={15} strokeWidth={1.75} aria-hidden="true" />
                      {b.job.area}, {b.job.city.name}
                    </span>
                  </div>
                </Row>
              )
            })}
          </RowList>
          <ShowMore
            hasMore={bookings.hasMore}
            busy={bookings.loadingMore}
            error={bookings.moreError}
            onClick={bookings.loadMore}
          />
        </>
      )}
    </div>
  )
}
