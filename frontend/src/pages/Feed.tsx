import { Inbox, Wrench } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { Bilingual } from '../components/Bilingual'
import { JobRow } from '../components/JobCard'
import {
  Avatar,
  buttonClass,
  Card,
  CategoryIcon,
  CategoryPill,
  Chips,
  EmptyState,
  ErrorState,
  ListSkeleton,
  PageHeader,
  RowList,
  ShowMore,
  Stars,
  textLink,
} from '../components/ui'
import { both, L } from '../i18n/labels'
import { api } from '../lib/api'
import { AVAILABILITY_LABEL } from '../lib/format'
import { usePaged, useResource } from '../lib/hooks'
import type { WorkerProfile } from '../lib/types'

/** Desktop sidebar: who the feed is for, and what it matches on. */
function ProfileCard({ p }: { p: WorkerProfile }) {
  return (
    <Card className="p-5">
      <div className="flex flex-col items-center text-center">
        <Avatar name={p.full_name} size="lg" availability={p.availability} />
        <p className="mt-3 text-lg font-semibold">{p.full_name}</p>
        <p className="text-sm text-fg-2">
          {both(AVAILABILITY_LABEL[p.availability])} · {p.city.name}
        </p>
        <div className="mt-2 text-sm">
          <Stars rating={p.avg_rating} count={p.rating_count} />
        </div>
      </div>
      {p.skills.length > 0 && (
        <div className="mt-5 border-t border-line pt-4">
          <p className="mb-2 text-caption font-semibold text-fg-2"><Bilingual label={L.yourTrades} /></p>
          <div className="flex flex-wrap gap-2">
            {p.skills.map((s) => (
              <CategoryPill key={s.category.category_id} category={s.category} />
            ))}
          </div>
        </div>
      )}
      <Link to="/profile" className={buttonClass('secondary', 'sm', 'mt-5 w-full')}>
        <Bilingual label={L.editProfile} />
      </Link>
    </Card>
  )
}

export default function Feed() {
  const { user } = useAuth()
  const [params, setParams] = useSearchParams()
  const categoryId = Number(params.get('trade')) || 0

  // The worker's own trades are the useful filters; the feed only holds jobs in them.
  const profile = useResource(() => api.myProfile(), [])
  const p = profile.data
  const skills = p?.skills ?? []
  const noTrades = p !== null && skills.length === 0

  const jobs = usePaged((page) => api.feed(page, categoryId || undefined), [categoryId])

  const pick = (id: number) => {
    if (id) params.set('trade', String(id))
    else params.delete('trade')
    setParams(params, { replace: true })
  }

  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_300px] lg:items-start lg:gap-8">
      <div className="min-w-0">
        <PageHeader title={L.feedTitle.en} ur={L.feedTitle.ur} meta={user && `Open jobs in ${user.city.name} that match your trades`} />

        {p?.availability === 'OFFLINE' && skills.length > 0 && (
          <div className="mb-4 flex flex-col gap-2 rounded-2xl border border-warning/25 bg-warning-bg px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm font-medium text-warning">
              <Bilingual label={L.offline} stacked />
            </p>
            <Link to="/profile" className={`${textLink} shrink-0 text-sm`}>
              <Bilingual label={L.change} />
            </Link>
          </div>
        )}

        {skills.length > 1 && (
          <div className="mb-4">
            <Chips
              label="Trade"
              value={categoryId}
              onChange={pick}
              options={[
                { value: 0, label: both(L.allTrades) },
                ...skills.map((s) => ({
                  value: s.category.category_id,
                  label: (
                    <>
                      <CategoryIcon iconKey={s.category.icon_key} size={16} />
                      {s.category.name_en} · {s.category.name_roman_urdu}
                    </>
                  ),
                })),
              ]}
            />
          </div>
        )}

        {jobs.loading ? (
          <ListSkeleton />
        ) : jobs.error ? (
          <ErrorState error={jobs.error} onRetry={jobs.reload} />
        ) : jobs.items.length === 0 ? (
          noTrades ? (
            <EmptyState
              icon={Wrench}
              title={L.noTrades.en}
              body={L.noTrades.ur}
              action={
                <Link to="/profile" className={buttonClass('primary')}>
                  <Bilingual label={L.addTrades} />
                </Link>
              }
            />
          ) : (
            <EmptyState icon={Inbox} title={both(L.noJobs)} body={both(L.noJobsBody)} />
          )
        ) : (
          <>
            <RowList>
              {jobs.items.map((j) => (
                <JobRow key={j.job_id} job={j} saveable />
              ))}
            </RowList>
            <ShowMore hasMore={jobs.hasMore} busy={jobs.loadingMore} error={jobs.moreError} onClick={jobs.loadMore} />
          </>
        )}
      </div>

      {p && (
        <aside className="hidden lg:sticky lg:top-24 lg:block">
          <ProfileCard p={p} />
        </aside>
      )}
    </div>
  )
}
