import { MapPin, Send, Users } from 'lucide-react'
import type { ReactNode } from 'react'
import { both, L } from '../i18n/labels'
import { ago, JOB_STATUS, money, plural } from '../lib/format'
import type { Job } from '../lib/types'
import { SaveButton } from './SaveButton'
import { Badge, CategoryPill, Row, RowTitle } from './ui'

interface JobRowProps {
  job: Job
  /** Show the save toggle (workers, on open jobs). */
  saveable?: boolean
  /** Told when the job is saved or unsaved from this row. */
  onSavedChange?: (saved: boolean) => void
  /** Replaces the status badge, such as "No longer open" on a saved job. */
  badge?: ReactNode
  /** False for a row that can no longer be opened. */
  link?: boolean
  /** Shown above the title instead of the posting time. */
  caption?: string
}

/** One job as a row of a RowList. The owner sees its status and bids; a worker, if they bid. */
export function JobRow({ job, saveable, onSavedChange, badge, link = true, caption }: JobRowProps) {
  const [label, tone] = JOB_STATUS[job.status]
  const direct = job.visibility === 'DIRECT'
  const showStatus = job.is_owner || job.status !== 'OPEN'

  return (
    <Row
      to={link ? `/jobs/${job.job_id}` : undefined}
      aside={
        saveable && <SaveButton key={String(job.is_saved)} jobId={job.job_id} saved={job.is_saved} onChange={onSavedChange} />
      }
    >
      <div className="flex items-center justify-between gap-3">
        <p className="text-caption text-fg-3">{caption ?? `Posted ${ago(job.created_at)}`}</p>
        {badge ??
          (showStatus ? (
            <Badge tone={tone}>{label}</Badge>
          ) : (
            job.has_bid &&
            (job.my_bid_status === 'REJECTED' ? (
              <Badge tone="off">{both(L.notChosen)}</Badge>
            ) : (
              <Badge tone="done">{both(L.bidSent)}</Badge>
            ))
          ))}
      </div>

      <div className="mt-1.5">
        <RowTitle>{job.title}</RowTitle>
      </div>

      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 text-sm text-fg-2">
        {job.budget !== null ? (
          <span>
            Budget: <span className="font-semibold text-fg tabular-nums">{money(job.budget)}</span>
          </span>
        ) : job.is_owner ? (
          L.budgetOpen.en
        ) : (
          both(L.budgetOpen)
        )}
        {direct && (
          <span className="inline-flex items-center gap-1 font-semibold text-info">
            <Send size={14} strokeWidth={2} aria-hidden="true" />
            {job.is_owner ? 'Direct request' : both(L.sentToYou)}
          </span>
        )}
      </div>

      {!job.is_owner && <p className="mt-2 line-clamp-2 text-control text-fg">{job.description}</p>}

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <CategoryPill category={job.category} />
        <span className="inline-flex items-center gap-1 text-caption text-fg-2">
          <MapPin size={15} strokeWidth={1.75} aria-hidden="true" />
          {job.area}, {job.city.name}
        </span>
        {job.is_owner && job.status === 'OPEN' && job.bid_count !== null && (
          <span
            className={`inline-flex items-center gap-1 text-caption ${job.bid_count ? 'font-semibold text-accent-ink' : 'text-fg-2'}`}
          >
            <Users size={15} strokeWidth={1.75} aria-hidden="true" />
            {job.bid_count ? plural(job.bid_count, 'bid') : 'No bids yet'}
          </span>
        )}
      </div>
    </Row>
  )
}
