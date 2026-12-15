import { ArrowRight, CircleCheck, Clock, Send, Users, X } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { Bilingual } from '../components/Bilingual'
import { FieldError, FormAlert, TextAreaField, TextField } from '../components/form'
import { ConfirmModal, Modal } from '../components/Modal'
import { SaveButton } from '../components/SaveButton'
import { useToast } from '../components/Toast'
import {
  Avatar,
  Badge,
  Button,
  buttonClass,
  Card,
  CategoryPill,
  Chips,
  DetailLayout,
  EmptyState,
  ErrorState,
  Facts,
  ListSkeleton,
  PageHeader,
  Section,
  Segmented,
  ShowMore,
  Spinner,
  Stars,
  textLink,
} from '../components/ui'
import { both, L, type Label } from '../i18n/labels'
import { api, ApiError, errorMessage } from '../lib/api'
import { ago, AVAILABILITY, BID_STATUS, eta, ETA_OPTIONS, JOB_STATUS, money, plural } from '../lib/format'
import { usePaged, useResource } from '../lib/hooks'
import { markSafetySeen, safetySeen } from '../lib/safety'
import type { Bid, BidSort, FeeType, Job } from '../lib/types'

// Codes that mean the page is out of date: reload it so the user sees why.
const STALE = new Set([
  'JOB_NOT_OPEN',
  'BID_NOT_PENDING',
  'DUPLICATE_BID',
  'PRICE_REQUEST_OPEN',
  'PRICE_REQUEST_LIMIT',
])
const isStale = (err: unknown) => err instanceof ApiError && STALE.has(err.code)

// ---- Customer side: the bids on your job ----

const SORTS: { value: BidSort; label: string }[] = [
  { value: 'price', label: 'Lowest price' },
  { value: 'eta', label: 'Soonest' },
  { value: 'rating', label: 'Top rated' },
]

/** How the last request for a lower price went. */
function PriceStatus({ bid }: { bid: Bid }) {
  const r = bid.price_request
  if (!r) return null
  const asked = money(r.asked, bid.fee_type)
  const old = money(r.old_amount, bid.fee_type)
  const text = {
    AGREED: `Agreed to your price. It was ${old}.`,
    NEW_PRICE: `You asked for ${asked}. This is their new price; it was ${old}.`,
    KEPT: `You asked for ${asked}. They kept their price.`,
  }
  return (
    <p className="mt-3 text-sm text-fg-2 sm:pl-15">
      {r.answer ? text[r.answer] : `You asked for ${asked}. Waiting for the worker’s answer.`}
    </p>
  )
}

interface BidCardProps {
  bid: Bid
  /** The job is open, so the bid can be answered. */
  open: boolean
  onAccept: () => void
  onAsk: () => void
  onDecline: () => void
}

function BidCard({ bid, open, onAccept, onAsk, onDecline }: BidCardProps) {
  const w = bid.worker
  const [label, tone] = BID_STATUS[bid.status]
  const waiting = bid.price_request?.answer === null
  const canAsk = !waiting && bid.price_requests_left > 0 && bid.amount > 1
  return (
    <li className="px-4 py-5 sm:px-6">
      <div className="flex items-start gap-3">
        <Avatar name={w.full_name} availability={w.availability} />
        <div className="min-w-0 flex-1">
          <Link
            to={`/workers/${w.worker_id}`}
            className="text-lg leading-snug font-semibold text-fg underline-offset-4 outline-none hover:text-accent hover:underline focus-visible:underline"
          >
            {w.full_name}
          </Link>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-fg-2">
            <Stars rating={w.avg_rating} count={w.rating_count} />
            <span>{plural(w.experience_years, 'year')} experience</span>
            {w.availability !== 'AVAILABLE' && <span>{AVAILABILITY[w.availability]}</span>}
          </div>
        </div>
      </div>

      {bid.note && (
        <p className="mt-4 rounded-xl bg-page px-4 py-3 text-control text-fg-2 sm:ml-15">“{bid.note}”</p>
      )}
      <div className="mt-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-3 sm:pl-15">
        <div className="flex gap-6">
          <div>
            <p className="text-caption text-fg-3">Price</p>
            <p className="text-xl font-semibold tabular-nums">{money(bid.amount, bid.fee_type)}</p>
          </div>
          <div>
            <p className="text-caption text-fg-3">Can come in</p>
            <p className="inline-flex items-center gap-1.5 text-xl font-semibold">
              <Clock size={18} strokeWidth={2} aria-hidden="true" className="text-fg-3" />
              {eta(bid.eta_minutes)}
            </p>
          </div>
        </div>
        {bid.status !== 'PENDING' && <Badge tone={tone}>{label}</Badge>}
      </div>
      {bid.status === 'PENDING' && <PriceStatus bid={bid} />}
      {bid.status === 'PENDING' && open && (
        <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:pl-15">
          <Button onClick={onAccept}>Accept bid</Button>
          {canAsk && (
            <Button variant="secondary" onClick={onAsk}>
              Ask for a lower price
            </Button>
          )}
          <Button variant="ghost" onClick={onDecline} className="text-negative hover:bg-negative-bg">
            Decline
          </Button>
        </div>
      )}
    </li>
  )
}

/** Shown once, before a customer's first booking (NFR-SAF-3, BR-14). */
function SafetyNotice({ open, onClose, onAgree }: { open: boolean; onClose: () => void; onAgree: () => void }) {
  return (
    <Modal open={open} onClose={onClose} title="Before your first booking">
      <ul className="mt-3 flex list-disc flex-col gap-2 pl-5 text-control text-fg-2">
        <li>Karigar does not check workers’ IDs.</li>
        <li>The work is not insured by Karigar.</li>
        <li>Have someone else with you while the worker is there.</li>
      </ul>
      <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button variant="ghost" onClick={onClose}>
          Not now
        </Button>
        <Button onClick={onAgree}>I understand</Button>
      </div>
    </Modal>
  )
}

function AskModal({ bid, onClose, onDone }: { bid: Bid; onClose: () => void; onDone: () => void }) {
  const toast = useToast()
  const [amount, setAmount] = useState('')
  const [note, setNote] = useState('')
  const [errors, setErrors] = useState<{ amount?: string; note?: string }>({})
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const name = bid.worker.full_name.split(' ')[0]

  async function send() {
    const n = Number(amount)
    setError(null)
    if (n < 1) return setErrors({ amount: 'Enter the price you want to pay' })
    if (n >= bid.amount) return setErrors({ amount: `Enter less than ${money(bid.amount)}` })
    setBusy(true)
    try {
      await api.askLowerPrice(bid.bid_id, { amount: n, ...(note.trim() ? { note: note.trim() } : {}) })
      toast(`Sent to ${name}`)
      onDone()
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) {
        setErrors(err.fields)
      } else if (isStale(err)) {
        toast(errorMessage(err), 'error')
        onDone()
      } else {
        setError(errorMessage(err))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <ConfirmModal
      open
      onClose={onClose}
      title={`Ask ${name} for a lower price`}
      body={`The bid is ${money(bid.amount, bid.fee_type)}. You can ask ${plural(bid.price_requests_left, 'more time', 'more times')}.`}
      confirmLabel="Send"
      busy={busy}
      error={error}
      onConfirm={send}
    >
      <TextField
        label={bid.fee_type === 'HOURLY' ? 'Your price per hour' : 'Your price'}
        required
        prefix="Rs"
        inputMode="numeric"
        value={amount}
        onChange={(e) => {
          setAmount(e.target.value.replace(/[^\d]/g, '').slice(0, 8))
          setErrors({})
        }}
        error={errors.amount}
        className="tabular-nums"
        autoFocus
      />
      <TextAreaField
        label="Note"
        placeholder="Optional"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        error={errors.note}
        maxLength={200}
        rows={2}
      />
    </ConfirmModal>
  )
}

function Bids({ job, onStale }: { job: Job; onStale: () => void }) {
  const navigate = useNavigate()
  const toast = useToast()
  const [sort, setSort] = useState<BidSort>('price')
  const bids = usePaged((page) => api.jobBids(job.job_id, sort, page), [job.job_id, sort, job.status])
  const { user } = useAuth()
  const [chosen, setChosen] = useState<Bid | null>(null)
  // The bid waiting behind the safety notice.
  const [held, setHeld] = useState<Bid | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [asking, setAsking] = useState<Bid | null>(null)
  const [declining, setDeclining] = useState<Bid | null>(null)

  async function decline() {
    if (!declining) return
    setBusy(true)
    setError(null)
    try {
      await api.declineBid(declining.bid_id)
      toast('Bid declined')
      setDeclining(null)
      bids.reload()
    } catch (err) {
      setError(errorMessage(err))
      if (isStale(err)) {
        bids.reload()
        onStale()
      }
    } finally {
      setBusy(false)
    }
  }

  async function accept() {
    if (!chosen) return
    setBusy(true)
    setError(null)
    try {
      const booking = await api.acceptBid(chosen.bid_id)
      toast(`Booked ${chosen.worker.full_name}`)
      navigate(`/bookings/${booking.booking_id}`)
    } catch (err) {
      setError(errorMessage(err))
      if (isStale(err)) {
        bids.reload()
        onStale()
      }
    } finally {
      setBusy(false)
    }
  }

  const open = job.status === 'OPEN'

  return (
    <Section title={job.bid_count ? `Bids (${job.bid_count})` : 'Bids'}>
      {bids.items.length > 1 && (
        <div className="mb-4">
          <Chips label="Sort bids" options={SORTS} value={sort} onChange={setSort} />
        </div>
      )}
      {bids.loading ? (
        <ListSkeleton rows={2} />
      ) : bids.error ? (
        <ErrorState error={bids.error} onRetry={bids.reload} />
      ) : bids.items.length === 0 ? (
        <EmptyState icon={Users} title={open ? 'No bids yet' : 'No bids'} body={open ? 'Workers in your area will send their price here' : undefined} />
      ) : (
        <>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
            {bids.items.map((b) => (
              <BidCard
                key={b.bid_id}
                bid={b}
                open={open}
                onAsk={() => setAsking(b)}
                onDecline={() => {
                  setError(null)
                  setDeclining(b)
                }}
                onAccept={() => {
                  setError(null)
                  if (user && !safetySeen(user.user_id)) setHeld(b)
                  else setChosen(b)
                }}
              />
            ))}
          </ul>
          <ShowMore hasMore={bids.hasMore} busy={bids.loadingMore} error={bids.moreError} onClick={bids.loadMore} />
        </>
      )}

      <SafetyNotice
        open={held !== null}
        onClose={() => setHeld(null)}
        onAgree={() => {
          if (user) markSafetySeen(user.user_id)
          setChosen(held)
          setHeld(null)
        }}
      />
      <ConfirmModal
        open={chosen !== null}
        onClose={() => setChosen(null)}
        title={`Book ${chosen?.worker.full_name ?? ''}?`}
        body={chosen && `${money(chosen.amount, chosen.fee_type)}. Other bids will be declined.`}
        confirmLabel="Accept bid"
        busy={busy}
        error={error}
        onConfirm={accept}
      />
      {asking && (
        <AskModal
          bid={asking}
          onClose={() => setAsking(null)}
          onDone={() => {
            setAsking(null)
            bids.reload()
            onStale()
          }}
        />
      )}
      <ConfirmModal
        open={declining !== null}
        onClose={() => setDeclining(null)}
        title={`Decline ${declining?.worker.full_name ?? ''}’s bid?`}
        body={
          job.visibility === 'DIRECT'
            ? 'They can’t bid on this job again, and no one else was asked. Cancel the job if you no longer need it.'
            : 'They can’t bid on this job again. Your job stays open for other workers.'
        }
        confirmLabel="Decline bid"
        danger
        busy={busy}
        error={error}
        onConfirm={decline}
      />
    </Section>
  )
}

// ---- Worker side: bid, or decline a direct request ----

type BidField = 'amount' | 'fee_type' | 'eta_minutes' | 'note'

function BidForm({ job, onSent, onStale }: { job: Job; onSent: () => void; onStale: () => void }) {
  const toast = useToast()
  const [amount, setAmount] = useState('')
  const [fee, setFee] = useState<FeeType>('FLAT')
  const [etaMin, setEtaMin] = useState<number | null>(null)
  const [note, setNote] = useState('')
  const [errors, setErrors] = useState<Partial<Record<BidField, string>>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    const n = Number(amount)
    const found: Partial<Record<BidField, string>> = {
      amount: !amount ? both(L.errPrice) : n < 1 || n > 10_000_000 ? both(L.errPriceRange) : undefined,
      eta_minutes: etaMin === null ? both(L.errArrival) : undefined,
      note: note.trim().length > 200 ? 'At most 200 characters' : undefined,
    }
    setErrors(found)
    if (found.amount || found.eta_minutes || found.note) return

    setBusy(true)
    try {
      await api.submitBid(job.job_id, {
        amount: n,
        fee_type: fee,
        eta_minutes: etaMin!,
        ...(note.trim() ? { note: note.trim() } : {}),
      })
      toast(both(L.bidSent))
      onSent()
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) {
        const { _: general, ...fields } = err.fields
        setErrors(fields)
        setFormError(general ?? null)
      } else {
        if (isStale(err)) {
          // The page reloads and this form goes away, so say why in a toast.
          toast(errorMessage(err), 'error')
          onStale()
        } else {
          setFormError(errorMessage(err))
        }
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
      {formError && <FormAlert>{formError}</FormAlert>}
      <div className="grid gap-5 sm:grid-cols-2">
        <TextField
          label={<Bilingual label={L.yourPrice} />}
          required
          prefix="Rs"
          inputMode="numeric"
          placeholder="1500"
          value={amount}
          onChange={(e) => setAmount(e.target.value.replace(/[^\d]/g, '').slice(0, 8))}
          error={errors.amount}
          className="tabular-nums"
        />
        <div>
          <p className="mb-2 text-control font-semibold">
            <Bilingual label={L.fee} />
          </p>
          <Segmented
            label="Fee"
            value={fee}
            onChange={setFee}
            options={[
              { value: 'FLAT', label: <Bilingual label={L.wholeJob} stacked /> },
              { value: 'HOURLY', label: <Bilingual label={L.perHour} stacked /> },
            ]}
          />
          {errors.fee_type && <FieldError>{errors.fee_type}</FieldError>}
        </div>
      </div>

      <div>
        <p className="mb-2 text-control font-semibold">
          <Bilingual label={L.canComeIn} />
          <span aria-hidden="true" className="ml-0.5 text-accent">*</span>
        </p>
        <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
          {ETA_OPTIONS.map((m) => {
            const on = etaMin === m
            return (
              <button
                key={m}
                type="button"
                aria-pressed={on}
                onClick={() => {
                  setEtaMin(m)
                  setErrors((er) => ({ ...er, eta_minutes: undefined }))
                }}
                className={`h-11 rounded-full border text-sm font-semibold outline-none transition-[background-color,border-color,color] duration-150 focus-visible:ring-3 focus-visible:ring-accent/30 ${
                  on
                    ? 'border-accent bg-accent-soft text-accent-ink'
                    : errors.eta_minutes
                      ? 'border-negative/60 text-fg-2'
                      : 'border-line text-fg-2 hover:border-fg-3/50'
                }`}
              >
                {eta(m)}
              </button>
            )
          })}
        </div>
        {errors.eta_minutes && <FieldError>{errors.eta_minutes}</FieldError>}
      </div>

      <TextAreaField
        label={<Bilingual label={L.note} />}
        placeholder={both(L.optional)}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        error={errors.note}
        maxLength={200}
        rows={2}
      />

      <div>
        <Button type="submit" icon={Send} busy={busy} className="w-full sm:w-auto sm:min-w-44">
          <Bilingual label={L.submitBid} />
        </Button>
      </div>
    </form>
  )
}

function DeclineButton({ job, onDone }: { job: Job; onDone: (j: Job) => void }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function decline() {
    if (note.trim().length > 200) return setError('Keep the reason under 200 characters')
    setBusy(true)
    setError(null)
    try {
      onDone(await api.declineJob(job.job_id, note.trim() || undefined))
      setOpen(false)
      toast(both(L.declined))
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Button variant="danger" icon={X} onClick={() => setOpen(true)} className="w-full">
        <Bilingual label={L.decline} />
      </Button>
      <ConfirmModal
        open={open}
        onClose={() => setOpen(false)}
        title={both(L.declineTitle)}
        confirmLabel={both(L.decline)}
        cancelLabel={both(L.notNow)}
        danger
        busy={busy}
        error={error}
        onConfirm={decline}
      >
        <TextAreaField
          label={<Bilingual label={L.reason} />}
          placeholder={both(L.optional)}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          maxLength={200}
          rows={2}
        />
      </ConfirmModal>
    </>
  )
}

// ---- The page ----

export default function JobDetail() {
  const id = Number(useParams().id)
  const { user } = useAuth()
  const toast = useToast()
  const job = useResource(() => api.job(id), [id])
  const [cancelOpen, setCancelOpen] = useState(false)
  const [cancelBusy, setCancelBusy] = useState(false)
  const [cancelError, setCancelError] = useState<string | null>(null)

  const j = job.data
  if (job.error && !j) return <ErrorState error={job.error} onRetry={job.reload} />
  if (!j) return <Spinner />

  const [label, tone] = JOB_STATUS[j.status]
  const open = j.status === 'OPEN'
  const direct = j.visibility === 'DIRECT'
  const iAmTarget = direct && j.target_worker?.user_id === user?.user_id

  async function cancel() {
    setCancelBusy(true)
    setCancelError(null)
    try {
      job.set(await api.cancelJob(id))
      setCancelOpen(false)
      toast('Job cancelled')
    } catch (err) {
      setCancelError(errorMessage(err))
      if (isStale(err)) job.reload()
    } finally {
      setCancelBusy(false)
    }
  }

  // Roman Urdu for workers; the owner of the job sees the same page in English.
  const worker = !j.is_owner
  const text = (l: Label) => (worker ? both(l) : l.en)

  const facts: [string, ReactNode, 'wide'?][] = [[text(L.location), `${j.area}, ${j.city.name}`]]
  if (j.address_detail) facts.push([text(L.address), j.address_detail])
  if (j.is_owner && j.target_worker) {
    facts.push([
      'Sent to',
      <Link key="to" to={`/workers/${j.target_worker.user_id}`} className={textLink}>
        {j.target_worker.full_name}
      </Link>,
    ])
  }
  if (!j.is_owner) facts.push(['Customer', j.customer.full_name])

  const side = (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-3">
        <Badge tone={tone}>{label}</Badge>
        <span className="text-caption text-fg-3">Posted {ago(j.created_at)}</span>
      </div>
      <p className="mt-4 text-caption text-fg-3">{text(L.budget)}</p>
      <p className="text-2xl font-semibold tabular-nums">{j.budget !== null ? money(j.budget) : text(L.openToOffers)}</p>
      {j.is_owner && open && j.bid_count !== null && (
        <p className="mt-1 text-sm font-semibold text-accent-ink">{j.bid_count ? plural(j.bid_count, 'bid') : 'No bids yet'}</p>
      )}

      <div className="mt-5 flex flex-col gap-2">
        {j.booking_id && (
          <Link to={`/bookings/${j.booking_id}`} className={buttonClass('primary', 'md', 'w-full')}>
            {text(L.viewBooking)}
            <ArrowRight size={18} strokeWidth={2} aria-hidden="true" />
          </Link>
        )}
        {worker && open && !j.has_bid && (
          <a href="#bid" className={buttonClass('primary', 'md', 'w-full lg:hidden')}>
            <Bilingual label={L.sendBid} />
          </a>
        )}
        {worker && open && j.has_bid && j.my_bid_status === 'REJECTED' && (
          <p className="rounded-xl bg-page px-4 py-3 text-control font-semibold text-fg-2">
            <Bilingual label={L.notChosen} />
          </p>
        )}
        {worker && open && j.has_bid && j.my_bid_status !== 'REJECTED' && (
          <div className="rounded-xl bg-positive-bg px-4 py-3">
            <p className="flex items-center gap-2 text-control font-semibold text-positive-ink">
              <CircleCheck size={18} strokeWidth={2} aria-hidden="true" />
              <Bilingual label={L.bidSent} />
            </p>
            <p className="mt-0.5 text-sm text-fg-2">
              <Bilingual label={L.willHear} stacked />
            </p>
            <Link to="/bids" className={`${textLink} mt-2 inline-block text-sm`}>
              <Bilingual label={L.bidsTitle} />
            </Link>
          </div>
        )}
        {worker && user?.is_worker && (open || j.is_saved) && (
          <SaveButton
            key={String(j.is_saved)}
            look="full"
            jobId={j.job_id}
            saved={j.is_saved}
            onChange={(is_saved) => job.set({ ...j, is_saved })}
          />
        )}
        {iAmTarget && open && <DeclineButton job={j} onDone={job.set} />}
        {j.is_owner && open && (
          <Button
            variant="danger"
            className="w-full"
            onClick={() => {
              setCancelError(null)
              setCancelOpen(true)
            }}
          >
            Cancel job
          </Button>
        )}
      </div>
    </Card>
  )

  const main = (
    <>
      {j.cancel_note && (
        <div className="mb-4 rounded-2xl border border-line bg-card px-4 py-3 text-control">
          <span className="font-semibold">Declined: </span>
          {j.cancel_note}
        </div>
      )}

      <Card className="p-5 sm:p-6">
        <div className="flex flex-wrap gap-2">
          <CategoryPill category={j.category} />
          {direct && (
            <span className="inline-flex h-8 items-center gap-1.5 rounded-full bg-info-bg px-3 text-caption font-semibold text-info">
              <Send size={14} strokeWidth={2} aria-hidden="true" />
              {iAmTarget ? both(L.sentToYou) : 'Direct request'}
            </span>
          )}
        </div>
        <p className="mt-4 text-control leading-7 whitespace-pre-line wrap-break-word text-fg">{j.description}</p>
        <div className="mt-6 border-t border-line pt-5">
          <Facts items={facts} />
        </div>
      </Card>

      {j.is_owner && (open || (j.bid_count ?? 0) > 0) && <Bids job={j} onStale={job.reload} />}

      {worker && open && !j.has_bid && (
        <section id="bid" className="mt-8 scroll-mt-24">
          <h2 className="mb-3 text-lg font-semibold">
            <Bilingual label={L.sendBid} />
          </h2>
          <Card className="p-5 sm:p-6">
            <BidForm job={j} onSent={() => job.set({ ...j, has_bid: true, my_bid_status: 'PENDING' })} onStale={job.reload} />
          </Card>
        </section>
      )}
    </>
  )

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader back={j.is_owner ? '/jobs' : '/feed'} title={j.title} />
      <DetailLayout main={main} side={side} />

      <ConfirmModal
        open={cancelOpen}
        onClose={() => setCancelOpen(false)}
        title="Cancel this job?"
        body={j.bid_count ? 'Its bids will be declined.' : undefined}
        confirmLabel="Cancel job"
        cancelLabel="Keep job"
        danger
        busy={cancelBusy}
        error={cancelError}
        onConfirm={cancel}
      />
    </div>
  )
}
