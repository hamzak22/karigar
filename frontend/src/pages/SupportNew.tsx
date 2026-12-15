import { CalendarCheck, Tag } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { FormAlert, SelectField, SubmitButton, TextAreaField, TextField } from '../components/form'
import { useToast } from '../components/Toast'
import { Card, PageHeader } from '../components/ui'
import { api, ApiError, errorMessage } from '../lib/api'
import { SUPPORT_TOPICS, when } from '../lib/format'
import type { Booking, SupportTopic } from '../lib/types'
import type { Errors } from '../lib/validation'

type Field = 'topic' | 'subject' | 'message' | 'booking_id'

interface Values {
  topic: SupportTopic | ''
  subject: string
  message: string
  booking_id: string
}

// Mirrors backend/app/schemas/support.py.
function validate(v: Values): Errors<Field> {
  const e: Errors<Field> = {}
  if (!v.topic) e.topic = 'Choose what this is about'
  const subject = v.subject.trim()
  if (subject.length < 3) e.subject = 'Add a short subject (at least 3 characters)'
  else if (subject.length > 100) e.subject = 'Keep the subject to 100 characters'
  const message = v.message.trim()
  if (message.length < 10) e.message = 'Tell us a little more (at least 10 characters)'
  else if (message.length > 2000) e.message = 'Keep the message to 2000 characters'
  return e
}

/** Topics where naming the booking helps the team most. */
const BOOKING_TOPICS: SupportTopic[] = ['BOOKING', 'PAYMENT', 'SAFETY']

export default function SupportNew() {
  const navigate = useNavigate()
  const toast = useToast()
  // "Report a problem" on a booking opens this form with that booking chosen.
  const about = /^[1-9]\d*$/.exec(useSearchParams()[0].get('booking') ?? '')?.[0] ?? ''
  const [values, setValues] = useState<Values>({
    topic: about ? 'BOOKING' : '',
    subject: '',
    message: '',
    booking_id: about,
  })
  const [errors, setErrors] = useState<Errors<Field>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitted, setSubmitted] = useState(false)
  const [busy, setBusy] = useState(false)
  const [bookings, setBookings] = useState<Booking[] | null>(null)

  // The most recent bookings, to pick one from. Optional: the form works without them.
  useEffect(() => {
    let current = true
    const recent = api.bookings(1).then((p) => p.items, () => [])
    const chosen = about ? api.booking(Number(about)).catch(() => null) : Promise.resolve(null)
    void Promise.all([recent, chosen]).then(([items, one]) => {
      if (!current) return
      // An older booking is not among the recent ones.
      setBookings(one && !items.some((b) => b.booking_id === one.booking_id) ? [one, ...items] : items)
      // Not theirs, or not loaded: leave it out rather than send an id they cannot see.
      if (about && !one) setValues((v) => ({ ...v, booking_id: v.booking_id === about ? '' : v.booking_id }))
    })
    return () => {
      current = false
    }
  }, [about])

  const set = <K extends keyof Values>(key: K, value: Values[K]) => {
    const next = { ...values, [key]: value }
    setValues(next)
    if (submitted) setErrors(validate(next))
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setSubmitted(true)
    setFormError(null)
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length || !values.topic) return

    setBusy(true)
    try {
      const ticket = await api.createTicket({
        topic: values.topic,
        subject: values.subject.trim(),
        message: values.message.trim(),
        booking_id: values.booking_id ? Number(values.booking_id) : undefined,
      })
      toast('Request sent. We’ll reply here')
      navigate(`/help/requests/${ticket.ticket_id}`, { replace: true })
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) {
        const { _: general, ...fields } = err.fields
        setErrors(fields as Errors<Field>)
        setFormError(general ?? null)
      } else if (err instanceof ApiError && err.code === 'BOOKING_NOT_FOUND') {
        setErrors({ booking_id: err.message })
      } else {
        setFormError(errorMessage(err))
      }
      setBusy(false)
    }
  }

  const showBookings = Boolean(bookings?.length)
  const suggestBooking = values.topic !== '' && BOOKING_TOPICS.includes(values.topic)

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Contact support" meta="The Karigar team reads every request" back="/help" />
      <Card className="p-5 sm:p-6">
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
          {formError && <FormAlert>{formError}</FormAlert>}

          <SelectField
            label="What is it about?"
            icon={Tag}
            required
            value={values.topic}
            onChange={(e) => set('topic', e.target.value as SupportTopic)}
            error={errors.topic}
          >
            <option value="" disabled>
              Choose a topic
            </option>
            {Object.entries(SUPPORT_TOPICS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </SelectField>

          {showBookings && (
            <SelectField
              label="Which booking?"
              icon={CalendarCheck}
              hint={suggestBooking ? 'Picking the booking helps us sort it out faster' : 'Optional'}
              value={values.booking_id}
              onChange={(e) => set('booking_id', e.target.value)}
              error={errors.booking_id}
            >
              <option value="">Not about a booking</option>
              {bookings?.map((b) => (
                <option key={b.booking_id} value={b.booking_id}>
                  {b.job.title} · {when(b.created_at)}
                </option>
              ))}
            </SelectField>
          )}

          <TextField
            label="Subject"
            required
            maxLength={100}
            placeholder="For example: Worker did not arrive"
            value={values.subject}
            onChange={(e) => set('subject', e.target.value)}
            error={errors.subject}
          />

          <TextAreaField
            label="Message"
            required
            rows={6}
            maxLength={2000}
            placeholder="What happened, and when? Include anything that will help us look into it."
            value={values.message}
            onChange={(e) => set('message', e.target.value)}
            error={errors.message}
          />

          <SubmitButton busy={busy}>Send request</SubmitButton>
        </form>
      </Card>
    </div>
  )
}
