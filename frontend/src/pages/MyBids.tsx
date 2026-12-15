import { Clock, HandCoins, MapPin } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { PriceAnswer } from '../components/PriceAnswer'
import {
  Badge,
  buttonClass,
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
import { ago, BID_LABEL, BID_STATUS, eta, money } from '../lib/format'
import { usePaged } from '../lib/hooks'
import type { BidStatus } from '../lib/types'

const TABS: { value: BidStatus | ''; label: string }[] = [
  { value: '', label: both(L.all) },
  { value: 'PENDING', label: both(L.pending) },
  { value: 'ACCEPTED', label: both(L.accepted) },
  { value: 'REJECTED', label: both(L.notChosen) },
]

const EMPTY: Record<BidStatus | '', Label> = {
  '': L.noBids,
  PENDING: L.noPending,
  ACCEPTED: L.noAccepted,
  REJECTED: L.nothingHere,
}

export default function MyBids() {
  const [params, setParams] = useSearchParams()
  const status = (params.get('status') ?? '') as BidStatus | ''
  const bids = usePaged((page) => api.myBids(page, status || undefined), [status])

  const pick = (s: BidStatus | '') => {
    if (s) params.set('status', s)
    else params.delete('status')
    setParams(params, { replace: true })
  }

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title={L.bidsTitle.en} ur={L.bidsTitle.ur} />
      <Tabs label="Status" options={TABS} value={status} onChange={pick} />

      {bids.loading ? (
        <ListSkeleton />
      ) : bids.error ? (
        <ErrorState error={bids.error} onRetry={bids.reload} />
      ) : bids.items.length === 0 ? (
        <EmptyState
          icon={HandCoins}
          title={both(EMPTY[status])}
          action={
            !status && (
              <Link to="/feed" className={buttonClass('primary')}>
                {both(L.feedTitle)}
              </Link>
            )
          }
        />
      ) : (
        <>
          <RowList>
            {bids.items.map((b) => {
              const [, tone] = BID_STATUS[b.status]
              const jobGone = b.status === 'PENDING' && b.job.status === 'CANCELLED'
              const toAnswer = b.status === 'PENDING' && b.job.status === 'OPEN' && b.price_request?.answer === null
              return (
                <Row
                  key={b.bid_id}
                  to={b.booking_id ? `/bookings/${b.booking_id}` : `/jobs/${b.job.job_id}`}
                  footer={toAnswer && <PriceAnswer bid={b} onDone={bids.reload} />}
                >
                  <div className="flex items-center justify-between gap-3">
                    <p className="text-caption text-fg-3">Sent {ago(b.created_at)}</p>
                    <Badge tone={jobGone ? 'off' : tone}>{both(jobGone ? L.jobCancelled : BID_LABEL[b.status])}</Badge>
                  </div>
                  <div className="mt-1.5">
                    <RowTitle>{b.job.title}</RowTitle>
                  </div>
                  <p className="mt-1.5 text-sm text-fg-2">
                    {both(L.yourBid)}:{' '}
                    <span className="font-semibold text-fg tabular-nums">{money(b.amount, b.fee_type)}</span>
                    <span className="ml-3 inline-flex items-center gap-1">
                      <Clock size={15} strokeWidth={1.75} aria-hidden="true" />
                      {eta(b.eta_minutes)}
                    </span>
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
                    <CategoryPill category={b.job.category} />
                    <span className="inline-flex items-center gap-1 text-caption text-fg-2">
                      <MapPin size={15} strokeWidth={1.75} aria-hidden="true" />
                      {b.job.area}, {b.job.city.name}
                    </span>
                    {b.booking_id && <span className="text-caption font-semibold text-accent">{both(L.viewBooking)}</span>}
                  </div>
                </Row>
              )
            })}
          </RowList>
          <ShowMore hasMore={bids.hasMore} busy={bids.loadingMore} error={bids.moreError} onClick={bids.loadMore} />
        </>
      )}
    </div>
  )
}
