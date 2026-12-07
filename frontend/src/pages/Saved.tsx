import { Bookmark } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import { JobRow } from '../components/JobCard'
import {
  Badge,
  buttonClass,
  EmptyState,
  ErrorState,
  ListSkeleton,
  PageHeader,
  RowList,
  ShowMore,
} from '../components/ui'
import { api } from '../lib/api'
import { ago } from '../lib/format'
import { usePaged } from '../lib/hooks'

export default function Saved() {
  const saved = usePaged((page) => api.savedJobs(page), [])
  // Jobs removed here leave the list at once; the next load agrees with the server.
  const [removed, setRemoved] = useState<Set<number>>(new Set())
  const items = saved.items.filter((s) => !removed.has(s.job.job_id))

  const onChange = (jobId: number) => (isSaved: boolean) =>
    setRemoved((old) => {
      const next = new Set(old)
      if (isSaved) next.delete(jobId)
      else next.add(jobId)
      return next
    })

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="Saved jobs" meta="Jobs you’ve kept to come back to" />

      {saved.loading ? (
        <ListSkeleton />
      ) : saved.error ? (
        <ErrorState error={saved.error} onRetry={saved.reload} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title="No saved jobs"
          body="Tap the bookmark on a job in your feed to keep it here"
          action={
            <Link to="/feed" className={buttonClass('primary')}>
              Find work
            </Link>
          }
        />
      ) : (
        <>
          <RowList>
            {items.map(({ job, available, saved_at }) => (
              <JobRow
                key={job.job_id}
                job={job}
                saveable
                onSavedChange={onChange(job.job_id)}
                caption={`Saved ${ago(saved_at)}`}
                // A closed job stays until removed, flagged (REQ-SAVE-4); open it only if
                // there is still something there for this worker.
                badge={available ? undefined : <Badge tone="off">No longer open</Badge>}
                link={available || job.has_bid || job.booking_id !== null}
              />
            ))}
          </RowList>
          <ShowMore hasMore={saved.hasMore} busy={saved.loadingMore} error={saved.moreError} onClick={saved.loadMore} />
        </>
      )}
    </div>
  )
}
