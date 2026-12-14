import { MessageCircleReply } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { Badge, Card, ErrorState, PageHeader, Spinner, textLink } from '../components/ui'
import { api } from '../lib/api'
import { SUPPORT_TOPICS, TICKET_STATUS, when } from '../lib/format'
import { useResource } from '../lib/hooks'

export default function SupportTicket() {
  const id = Number(useParams().id)
  const ticket = useResource(() => api.ticket(id), [id])

  if (ticket.loading) return <Spinner />
  if (ticket.error || !ticket.data)
    return (
      <div className="mx-auto max-w-2xl">
        <PageHeader title="Request" back="/help" />
        <ErrorState error={ticket.error} onRetry={ticket.reload} />
      </div>
    )

  const t = ticket.data
  const [label, tone] = TICKET_STATUS[t.status]

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        title={t.subject}
        back="/help"
        meta={
          <span className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <Badge tone={tone}>{label}</Badge>
            <span>
              {SUPPORT_TOPICS[t.topic]} · Sent {when(t.created_at)}
            </span>
          </span>
        }
      />

      <Card className="p-5 sm:p-6">
        <p className="text-caption text-fg-3">Your message</p>
        <p className="mt-2 text-control leading-7 whitespace-pre-line wrap-break-word">{t.message}</p>
        {t.booking_id && (
          <p className="mt-4 border-t border-line pt-4 text-sm">
            About{' '}
            <Link to={`/bookings/${t.booking_id}`} className={textLink}>
              this booking
            </Link>
          </p>
        )}
      </Card>

      {t.reply ? (
        <div className="mt-4 rounded-2xl border border-accent/30 bg-accent-soft/40 p-5 sm:p-6">
          <p className="flex items-center gap-2 text-caption font-semibold text-accent-ink">
            <MessageCircleReply size={16} strokeWidth={2} aria-hidden="true" />
            Karigar team · {when(t.updated_at)}
          </p>
          <p className="mt-2 text-control leading-7 whitespace-pre-line wrap-break-word">{t.reply}</p>
        </div>
      ) : (
        <p className="mt-4 text-sm text-fg-2">
          {t.status === 'RESOLVED'
            ? 'The team has marked this as resolved.'
            : 'The team will reply here, and you’ll get a notification when they do.'}
        </p>
      )}
    </div>
  )
}
