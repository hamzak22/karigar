import { ClipboardList, Plus } from 'lucide-react'
import { Link } from 'react-router'
import { JobRow } from '../components/JobCard'
import { buttonClass, EmptyState, ErrorState, ListSkeleton, PageHeader, RowList, ShowMore } from '../components/ui'
import { api } from '../lib/api'
import { usePaged } from '../lib/hooks'

export default function MyJobs() {
  const jobs = usePaged((page) => api.myJobs(page), [])

  const postLink = (
    <Link to="/jobs/new" className={buttonClass('primary', 'md')}>
      <Plus size={18} strokeWidth={2} aria-hidden="true" />
      Post a job
    </Link>
  )

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader title="My jobs" action={jobs.items.length > 0 && <div className="hidden md:block">{postLink}</div>} />

      {jobs.loading ? (
        <ListSkeleton />
      ) : jobs.error ? (
        <ErrorState error={jobs.error} onRetry={jobs.reload} />
      ) : jobs.items.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title="No jobs yet"
          body="Post a job and workers near you will send their price"
          action={postLink}
        />
      ) : (
        <>
          <RowList>
            {jobs.items.map((j) => (
              <JobRow key={j.job_id} job={j} />
            ))}
          </RowList>
          <ShowMore hasMore={jobs.hasMore} busy={jobs.loadingMore} error={jobs.moreError} onClick={jobs.loadMore} />
        </>
      )}
    </div>
  )
}
