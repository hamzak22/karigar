import { CalendarCheck, MapPin } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import {
  Avatar,
  Badge,
  CategoryIcon,
  EmptyState,
  ErrorState,
  ListSkeleton,
  PageHeader,
  Pill,
  Row,
  RowList,
  RowTitle,
  ShowMore,
  Tabs,
} from '../components/ui'
import { api } from '../lib/api'
import { ago, BOOKING_STATUS, money } from '../lib/format'
import { usePaged } from '../lib/hooks'
import type { BookingStatus } from '../lib/types'

const TABS: { value: BookingStatus | ''; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'SCHEDULED', label: 'Scheduled' },
  { value: 'IN_PROGRESS', label: 'In progress' },
  { value: 'COMPLETED', label: 'Completed' },
  { value: 'CANCELLED', label: 'Cancelled' },
]

export default function Bookings() {
  // Each side sees its own bookings: the ones you hired for, or the ones you work on.
  const { side } = useAuth()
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
      <PageHeader title="Bookings" />
      <Tabs label="Status" options={TABS} value={status} onChange={pick} />

      {bookings.loading ? (
        <ListSkeleton />
      ) : bookings.error ? (
        <ErrorState error={bookings.error} onRetry={bookings.reload} />
      ) : bookings.items.length === 0 ? (
        <EmptyState
          icon={CalendarCheck}
          title={status ? 'Nothing here' : 'No bookings yet'}
          body={
            status
              ? undefined
              : side === 'CUSTOMER'
                ? 'Accept a bid on one of your jobs to book a worker'
                : 'When a customer accepts your bid, the booking shows up here'
          }
        />
      ) : (
        <>
          <RowList>
            {bookings.items.map((b) => {
              const [label, tone] = BOOKING_STATUS[b.status]
              const other = b.my_role === 'CUSTOMER' ? b.worker : b.customer
              return (
                <Row key={b.booking_id} to={`/bookings/${b.booking_id}`}>
                  <div className="flex items-center justify-between gap-3">
                    <p className="text-caption text-fg-3">Booked {ago(b.created_at)}</p>
                    {b.can_review ? <Badge tone="wait">Leave a review</Badge> : <Badge tone={tone}>{label}</Badge>}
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
                    <Pill>
                      <CategoryIcon iconKey={b.job.category.icon_key} size={15} />
                      {b.job.category.name_en}
                    </Pill>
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
