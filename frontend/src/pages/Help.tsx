import { ChevronDown, LifeBuoy, MessageSquarePlus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../auth/useAuth'
import {
  Badge,
  buttonClass,
  Card,
  ErrorState,
  ListSkeleton,
  PageHeader,
  Row,
  RowList,
  RowTitle,
  Section,
  ShowMore,
  Tabs,
} from '../components/ui'
import { api } from '../lib/api'
import { ago, SUPPORT_TOPICS, TICKET_STATUS } from '../lib/format'
import { usePaged } from '../lib/hooks'
import { FAQ, FAQ_GROUPS, type FaqGroup } from '../support/faq'

function Requests() {
  const list = usePaged((page) => api.tickets(page), [])
  if (list.loading) return <ListSkeleton rows={2} />
  if (list.error) return <ErrorState error={list.error} onRetry={list.reload} />
  if (list.items.length === 0) return null

  return (
    <Section title="Your requests">
      <RowList>
        {list.items.map((t) => {
          const [label, tone] = TICKET_STATUS[t.status]
          return (
            <Row key={t.ticket_id} to={`/help/requests/${t.ticket_id}`}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-caption text-fg-3">
                    {SUPPORT_TOPICS[t.topic]} · {ago(t.created_at)}
                  </p>
                  <div className="mt-1">
                    <RowTitle>{t.subject}</RowTitle>
                  </div>
                  {t.reply && <p className="mt-1 text-sm font-medium text-accent">The team has replied</p>}
                </div>
                <Badge tone={tone}>{label}</Badge>
              </div>
            </Row>
          )
        })}
      </RowList>
      <ShowMore hasMore={list.hasMore} busy={list.loadingMore} error={list.moreError} onClick={list.loadMore} />
    </Section>
  )
}

function Questions() {
  const { side } = useAuth()
  const [group, setGroup] = useState<FaqGroup>(side === 'WORKER' ? 'working' : 'hiring')
  return (
    <Section title="Common questions">
      <Tabs label="Questions about" options={FAQ_GROUPS} value={group} onChange={setGroup} />
      <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
        {FAQ[group].map((f) => (
          <li key={f.q}>
            <details className="group">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-4 py-4 text-control font-semibold outline-none transition-colors duration-150 hover:bg-page focus-visible:bg-page focus-visible:ring-3 focus-visible:ring-accent/35 focus-visible:ring-inset sm:px-6 [&::-webkit-details-marker]:hidden">
                {f.q}
                <ChevronDown
                  size={20}
                  strokeWidth={2}
                  aria-hidden="true"
                  className="shrink-0 text-fg-3 transition-transform duration-150 group-open:rotate-180"
                />
              </summary>
              <p className="px-4 pb-5 text-sm leading-6 text-fg-2 sm:px-6">{f.a}</p>
            </details>
          </li>
        ))}
      </ul>
    </Section>
  )
}

export default function Help() {
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Help & support" back="/account" />

      <Card className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:p-6">
        <span className="grid size-12 shrink-0 place-items-center rounded-full bg-accent-soft text-accent">
          <LifeBuoy size={24} strokeWidth={1.75} aria-hidden="true" />
        </span>
        <div className="flex-1">
          <p className="text-lg font-semibold">Something wrong with a job or booking?</p>
          <p className="mt-1 text-sm text-fg-2">Tell the Karigar team. You’ll get a notification when we reply</p>
        </div>
        <Link to="/help/new" className={buttonClass('primary', 'md', 'w-full sm:w-auto')}>
          <MessageSquarePlus size={18} strokeWidth={2} aria-hidden="true" />
          Contact support
        </Link>
      </Card>

      <Requests />
      <Questions />
    </div>
  )
}
