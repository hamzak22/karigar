import { Check, CircleCheck, Phone, Play, Star, Undo2 } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { Bilingual } from '../components/Bilingual'
import { FieldError, FormAlert, TextAreaField } from '../components/form'
import { ConfirmModal } from '../components/Modal'
import { useToast } from '../components/Toast'
import {
  Avatar,
  Badge,
  Button,
  buttonClass,
  Card,
  CategoryPill,
  DetailLayout,
  ErrorState,
  Facts,
  PageHeader,
  Section,
  Spinner,
  StarRow,
  textLink,
} from '../components/ui'
import { both, L, type Label } from '../i18n/labels'
import { api, ApiError, errorMessage } from '../lib/api'
import { BOOKING_LABEL, BOOKING_STATUS, money, phone, when } from '../lib/format'
import { useResource } from '../lib/hooks'
import type { Booking, BookingStatus } from '../lib/types'

// ---- Progress ----

function Steps({ b }: { b: Booking }) {
  const steps: [Label, string | null][] = [
    [L.stepBooked, b.created_at],
    [L.stepStarted, b.started_at],
    [L.stepDone, b.completed_at],
  ]
  // The step under way: the first one not reached yet.
  const current = steps.findIndex(([, at]) => !at)
  return (
    <ol className="flex" aria-label="Progress">
      {steps.map(([label, at], i) => {
        const done = Boolean(at)
        const next = i === current
        return (
          <li key={label.en} className="relative flex flex-1 flex-col items-center text-center">
            {i > 0 && (
              <span
                aria-hidden="true"
                className={`absolute top-4 right-1/2 h-0.5 w-full -translate-y-1/2 ${done ? 'bg-accent' : 'bg-line'}`}
              />
            )}
            <span
              aria-hidden="true"
              className={`relative z-10 grid size-8 place-items-center rounded-full border-2 text-sm font-semibold ${
                done
                  ? 'border-accent bg-accent text-white'
                  : next
                    ? 'border-accent bg-card text-accent'
                    : 'border-line bg-card text-fg-3'
              }`}
            >
              {done ? <Check size={16} strokeWidth={3} /> : i + 1}
            </span>
            <p className={`mt-2 text-sm font-semibold ${done || next ? 'text-fg' : 'text-fg-3'}`}>
              {b.my_role === 'WORKER' ? <Bilingual label={label} stacked /> : label.en}
              <span className="sr-only">{done ? ', done' : next ? ', next' : ''}</span>
            </p>
            {at && <p className="text-caption text-fg-3">{when(at)}</p>}
          </li>
        )
      })}
    </ol>
  )
}

// ---- Review (F8) ----

function StarPicker({ value, onChange, invalid }: { value: number; onChange: (n: number) => void; invalid?: boolean }) {
  return (
    <div role="radiogroup" aria-label="Rating" className="flex gap-1">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} star${n > 1 ? 's' : ''}`}
          onClick={() => onChange(n)}
          className="grid size-11 place-items-center rounded-lg outline-none transition-transform duration-150 focus-visible:ring-3 focus-visible:ring-accent/30 active:scale-90"
        >
          <Star
            size={32}
            aria-hidden="true"
            strokeWidth={n <= value ? 0 : 1.5}
            className={n <= value ? 'fill-star' : invalid ? 'text-negative/60' : 'text-fg-3/50'}
          />
        </button>
      ))}
    </div>
  )
}

function ReviewForm({ booking, onDone }: { booking: Booking; onDone: () => void }) {
  const toast = useToast()
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  const [errors, setErrors] = useState<{ rating?: string; comment?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    const found = {
      rating: rating ? undefined : 'Choose a rating',
      comment: comment.trim().length > 500 ? 'At most 500 characters' : undefined,
    }
    setErrors(found)
    if (found.rating || found.comment) return
    setBusy(true)
    try {
      await api.review(booking.booking_id, { rating, ...(comment.trim() ? { comment: comment.trim() } : {}) })
      toast('Thanks for the review')
      onDone()
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) {
        const { _: general, ...fields } = err.fields
        setErrors(fields)
        setFormError(general ?? null)
      } else {
        setFormError(errorMessage(err))
        if (err instanceof ApiError && err.status === 409) onDone()
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-4 sm:p-5">
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        {formError && <FormAlert>{formError}</FormAlert>}
        <div>
          <p className="mb-1 text-control font-semibold">How was {booking.worker.phone ? booking.worker.full_name.split(' ')[0] : 'the worker'}?</p>
          <StarPicker
            value={rating}
            onChange={(n) => {
              setRating(n)
              setErrors((er) => ({ ...er, rating: undefined }))
            }}
            invalid={Boolean(errors.rating)}
          />
          {errors.rating && <FieldError>{errors.rating}</FieldError>}
        </div>
        <TextAreaField
          label="Comment"
          placeholder="Optional"
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          error={errors.comment}
          maxLength={500}
          rows={3}
        />
        <div>
          <Button type="submit" busy={busy} className="w-full sm:w-auto">
            Submit review
          </Button>
        </div>
      </form>
    </Card>
  )
}

function ReviewShown({ review }: { review: NonNullable<Booking['review']> }) {
  return (
    <Card className="p-5">
      <StarRow rating={review.rating} size={20} />
      {review.comment && <p className="mt-2 text-control text-fg">{review.comment}</p>}
    </Card>
  )
}

// ---- The page ----

export default function BookingDetail() {
  const id = Number(useParams().id)
  const toast = useToast()
  const booking = useResource(() => api.booking(id), [id])

  // The status change being confirmed, if any. Starting needs no confirmation.
  const [pending, setPending] = useState<BookingStatus | null>(null)
  const [reason, setReason] = useState('')
  const [reasonError, setReasonError] = useState<string | undefined>()
  const [busy, setBusy] = useState<BookingStatus | null>(null)
  const [modalError, setModalError] = useState<string | null>(null)

  const b = booking.data
  if (booking.error && !b) return <ErrorState error={booking.error} onRetry={booking.reload} />
  if (!b) return <Spinner />

  // Roman Urdu only when working: the customer sees the same page in English.
  const customer = b.my_role === 'CUSTOMER'
  const text = (label: Label) => (customer ? label.en : both(label))

  async function move(status: BookingStatus) {
    if (status === 'CANCELLED') {
      const r = reason.trim()
      if (!r) return setReasonError(text(L.errReason))
      if (r.length > 200) return setReasonError('At most 200 characters')
    }
    const sendingBack = status === 'IN_PROGRESS' && b?.status === 'AWAITING_CONFIRMATION'
    if (sendingBack && !reason.trim()) return setReasonError('Say what is not finished')
    setBusy(status)
    setModalError(null)
    try {
      const updated = await api.changeBookingStatus(id, {
        status,
        ...(status === 'CANCELLED' || sendingBack ? { reason: reason.trim() } : {}),
      })
      booking.set(updated)
      setPending(null)
      if (sendingBack) toast('Sent back to the worker')
      else if (status === 'COMPLETED') toast('Job completed')
      else
        toast(
          text(
            status === 'IN_PROGRESS' ? L.toastStarted : status === 'AWAITING_CONFIRMATION' ? L.toastDone : L.toastCancelled,
          ),
        )
    } catch (err) {
      if (err instanceof ApiError && err.fields.reason) {
        setReasonError(err.fields.reason)
      } else if (pending) {
        setModalError(errorMessage(err))
      } else {
        toast(errorMessage(err), 'error')
      }
      // Someone else moved it first: show where it stands now.
      if (err instanceof ApiError && err.status === 409) booking.reload()
    } finally {
      setBusy(null)
    }
  }

  const ask = (status: BookingStatus) => {
    setModalError(null)
    setReasonError(undefined)
    setReason('')
    setPending(status)
  }

  const [, tone] = BOOKING_STATUS[b.status]
  const other = customer ? b.worker : b.customer
  const waiting = b.status === 'AWAITING_CONFIRMATION'
  const live = waiting || b.status === 'SCHEDULED' || b.status === 'IN_PROGRESS'
  const can = (s: BookingStatus) => b.allowed_actions.includes(s)

  const facts: [string, ReactNode, 'wide'?][] = [[text(L.location), `${b.job.area}, ${b.job.city.name}`]]
  if (b.job.address_detail) facts.push([text(L.address), b.job.address_detail])
  const hasActions = b.allowed_actions.length > 0

  const side = (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-3">
        <Badge tone={tone}>{text(BOOKING_LABEL[b.status])}</Badge>
        <span className="text-caption text-fg-3">{b.fee_type === 'HOURLY' ? 'Hourly' : 'Fixed price'}</span>
      </div>
      <p className="mt-4 text-caption text-fg-3">{text(L.agreedPrice)}</p>
      <p className="text-2xl font-semibold tabular-nums">{money(b.agreed_price, b.fee_type)}</p>

      {/* The other party, with a call button while the job is live (REQ-BOOK-6). */}
      <div className="mt-5 flex items-center gap-3 border-t border-line pt-5">
        <Avatar name={other.full_name} />
        <div className="min-w-0 flex-1">
          <p className="text-caption text-fg-3">{customer ? 'Worker' : 'Customer'}</p>
          {customer && other.phone ? (
            <Link to={`/workers/${other.user_id}`} className={`${textLink} block truncate text-control`}>
              {other.full_name}
            </Link>
          ) : (
            <p className="truncate text-control font-semibold">{other.full_name}</p>
          )}
          {/* A deleted account has no number, and no profile to open. */}
          {other.phone && <p className="text-sm text-fg-2 tabular-nums">{phone(other.phone)}</p>}
        </div>
      </div>

      <div className="mt-5 flex flex-col gap-2">
        {can('IN_PROGRESS') && !waiting && (
          <Button icon={Play} busy={busy === 'IN_PROGRESS'} onClick={() => move('IN_PROGRESS')} className="w-full">
            {text(L.startJob)}
          </Button>
        )}
        {can('AWAITING_CONFIRMATION') && (
          <Button icon={CircleCheck} onClick={() => ask('AWAITING_CONFIRMATION')} className="w-full">
            {text(L.markDone)}
          </Button>
        )}
        {/* Only the customer gets these two. */}
        {can('COMPLETED') && (
          <Button icon={CircleCheck} onClick={() => ask('COMPLETED')} className="w-full">
            Confirm completion
          </Button>
        )}
        {can('IN_PROGRESS') && waiting && (
          <Button variant="secondary" icon={Undo2} onClick={() => ask('IN_PROGRESS')} className="w-full">
            Not finished
          </Button>
        )}
        {live && other.phone && (
          <a href={`tel:${other.phone}`} className={buttonClass(hasActions ? 'secondary' : 'primary', 'md', 'w-full')}>
            <Phone size={18} strokeWidth={2} aria-hidden="true" />
            Call {other.full_name.split(' ')[0]}
          </a>
        )}
        {can('CANCELLED') && (
          <Button variant="ghost" onClick={() => ask('CANCELLED')} className="w-full text-negative hover:bg-negative-bg">
            {text(L.cancelBooking)}
          </Button>
        )}
        {b.status !== 'SCHEDULED' && (
          <Link to={`/help/new?booking=${b.booking_id}`} className={`${textLink} mt-2 self-center text-sm`}>
            {text(L.reportProblem)}
          </Link>
        )}
      </div>
    </Card>
  )

  const main = (
    <>
      <Card className="p-5 sm:p-6">
        {b.status === 'CANCELLED' ? (
          <p className="text-control">
            <span className="font-semibold">
              Cancelled by{' '}
              {b.cancelled_by === b.my_role ? 'you' : b.cancelled_by === 'CUSTOMER' ? 'the customer' : 'the worker'}
              {b.cancel_reason ? ': ' : ''}
            </span>
            {b.cancel_reason}
          </p>
        ) : (
          <Steps b={b} />
        )}
        {waiting && (
          <div className="mt-5 border-t border-line pt-4 text-control">
            <p className="font-semibold">
              {customer ? 'The worker says the job is done. Is it finished?' : both(L.waitingForCustomer)}
            </p>
            {b.confirm_by && (
              <p className="mt-1 text-sm text-fg-2">
                {customer ? 'If you don’t answer, it completes on' : both(L.completesBy)}
                {customer ? ' ' : ': '}
                {when(b.confirm_by)}
              </p>
            )}
          </div>
        )}
        {b.status === 'IN_PROGRESS' && b.not_done_reason && (
          <div className="mt-5 border-t border-line pt-4 text-control">
            <p className="font-semibold">{customer ? 'You said it isn’t finished' : both(L.sentBack)}</p>
            <p className="mt-1 wrap-break-word text-fg-2">{b.not_done_reason}</p>
          </div>
        )}
      </Card>

      <Card className="mt-4 p-5 sm:p-6">
        <CategoryPill category={b.job.category} />
        <p className="mt-4 text-control leading-7 whitespace-pre-line wrap-break-word text-fg">{b.job.description}</p>
        <div className="mt-6 border-t border-line pt-5">
          <Facts items={facts} />
        </div>
        <Link to={`/jobs/${b.job.job_id}`} className={`${textLink} mt-5 inline-block text-sm`}>
          View job post
        </Link>
      </Card>

      {(b.can_review || b.review) && (
        <Section title={customer ? 'Your review' : 'Review'}>
          {b.review ? <ReviewShown review={b.review} /> : <ReviewForm booking={b} onDone={booking.reload} />}
        </Section>
      )}
    </>
  )

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader back="/bookings" title={b.job.title} />
      <DetailLayout main={main} side={side} />

      <ConfirmModal
        open={pending === 'AWAITING_CONFIRMATION'}
        onClose={() => setPending(null)}
        title={text(L.markDoneTitle)}
        cancelLabel={text(L.notNow)}
        confirmLabel={text(L.markDone)}
        busy={busy === 'AWAITING_CONFIRMATION'}
        error={modalError}
        onConfirm={() => move('AWAITING_CONFIRMATION')}
      >
        <p className="text-control text-fg-2">{text(L.markDoneBody)}</p>
      </ConfirmModal>

      <ConfirmModal
        open={pending === 'COMPLETED'}
        onClose={() => setPending(null)}
        title="Is the job finished?"
        cancelLabel="Not now"
        confirmLabel="Confirm completion"
        busy={busy === 'COMPLETED'}
        error={modalError}
        onConfirm={() => move('COMPLETED')}
      >
        <p className="text-control text-fg-2">This closes the booking and can’t be undone. You can then leave a review.</p>
      </ConfirmModal>

      <ConfirmModal
        open={pending === 'IN_PROGRESS'}
        onClose={() => setPending(null)}
        title="What isn’t finished?"
        cancelLabel="Not now"
        confirmLabel="Send back"
        busy={busy === 'IN_PROGRESS'}
        error={modalError}
        onConfirm={() => move('IN_PROGRESS')}
      >
        <TextAreaField
          label="What is left to do"
          required
          placeholder="The worker will see this"
          value={reason}
          onChange={(e) => {
            setReason(e.target.value)
            setReasonError(undefined)
          }}
          error={reasonError}
          maxLength={200}
          rows={2}
          autoFocus
        />
      </ConfirmModal>

      <ConfirmModal
        open={pending === 'CANCELLED'}
        onClose={() => setPending(null)}
        title={text(L.cancelBookingTitle)}
        confirmLabel={text(L.cancelBooking)}
        cancelLabel={text(L.keepIt)}
        danger
        busy={busy === 'CANCELLED'}
        error={modalError}
        onConfirm={() => move('CANCELLED')}
      >
        <TextAreaField
          label={text(L.reason)}
          required
          placeholder={customer ? L.tellThemWhy.en : both(L.tellThemWhy)}
          value={reason}
          onChange={(e) => {
            setReason(e.target.value)
            setReasonError(undefined)
          }}
          error={reasonError}
          maxLength={200}
          rows={2}
          autoFocus
        />
      </ConfirmModal>
    </div>
  )
}
