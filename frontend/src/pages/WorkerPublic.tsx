import { MapPin, MessageSquareText, Send } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import {
  Avatar,
  buttonClass,
  Card,
  CategoryIcon,
  DetailLayout,
  ErrorState,
  PageHeader,
  Section,
  Spinner,
  StarRow,
  Stars,
} from '../components/ui'
import { api } from '../lib/api'
import { ago, AVAILABILITY, money, plural } from '../lib/format'
import { useResource } from '../lib/hooks'

export default function WorkerPublic() {
  const id = Number(useParams().id)
  const { user } = useAuth()
  const worker = useResource(() => api.worker(id), [id])
  const w = worker.data

  if (worker.error) return <ErrorState error={worker.error} onRetry={worker.reload} />
  if (!w) return <Spinner />

  const own = user?.user_id === w.worker_id
  const canRequest = !own && w.availability !== 'OFFLINE'
  const from = w.skills.length ? Math.min(...w.skills.map((s) => s.hourly_rate)) : null

  const side = (
    <Card className="p-5">
      {from !== null && (
        <>
          <p className="text-caption text-fg-3">Rates from</p>
          <p className="text-2xl font-semibold tabular-nums">{money(from, 'HOURLY')}</p>
        </>
      )}
      <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-line pt-4">
        <div>
          <dt className="text-caption text-fg-3">Experience</dt>
          <dd className="text-control font-semibold">{plural(w.experience_years, 'year')}</dd>
        </div>
        <div>
          <dt className="text-caption text-fg-3">Reviews</dt>
          <dd className="text-control font-semibold">{w.rating_count}</dd>
        </div>
      </dl>
      {own ? (
        <Link to="/profile" className={buttonClass('secondary', 'md', 'mt-5 w-full')}>
          Edit profile
        </Link>
      ) : canRequest ? (
        <Link to={`/jobs/new?worker=${w.worker_id}`} className={buttonClass('primary', 'md', 'mt-5 w-full')}>
          <Send size={18} strokeWidth={2} aria-hidden="true" />
          Send a request
        </Link>
      ) : (
        <p className="mt-5 rounded-xl bg-raised px-4 py-3 text-sm font-medium text-fg-2">
          Offline right now, so requests are paused
        </p>
      )}
    </Card>
  )

  const main = (
    <>
      <Card className="p-5 sm:p-6">
        <div className="flex items-center gap-4">
          <Avatar name={w.full_name} size="lg" availability={w.availability} />
          <div className="min-w-0">
            <p className="text-xl font-semibold">{w.full_name}</p>
            <p className="mt-0.5 inline-flex items-center gap-1 text-sm text-fg-2">
              <MapPin size={15} strokeWidth={1.75} aria-hidden="true" />
              {w.city.name} · {AVAILABILITY[w.availability]}
            </p>
            <div className="mt-1 text-sm">
              <Stars rating={w.avg_rating} count={w.rating_count} />
            </div>
          </div>
        </div>
        {w.bio && (
          <p className="mt-5 border-t border-line pt-5 text-control leading-7 whitespace-pre-line text-fg">{w.bio}</p>
        )}
      </Card>

      <Section title="Trades and rates">
        <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
          {w.skills.map((s) => (
            <li key={s.category.category_id} className="flex items-center gap-3 px-4 py-4 sm:px-6">
              <span className="grid size-10 place-items-center rounded-full bg-accent-soft text-accent">
                <CategoryIcon iconKey={s.category.icon_key} size={20} />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-control font-semibold">{s.category.name_en}</span>
                <span className="block text-caption text-fg-3">{s.category.name_roman_urdu}</span>
              </span>
              <span className="text-control font-semibold tabular-nums">{money(s.hourly_rate, 'HOURLY')}</span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Recent reviews">
        {w.recent_reviews.length === 0 ? (
          <div className="flex items-center gap-3 rounded-2xl border border-line bg-card px-5 py-6 text-fg-2">
            <MessageSquareText size={20} strokeWidth={1.75} aria-hidden="true" />
            No reviews yet
          </div>
        ) : (
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
            {w.recent_reviews.map((r, i) => (
              <li key={i} className="px-4 py-5 sm:px-6">
                <div className="flex items-center justify-between gap-3">
                  <StarRow rating={r.rating} />
                  <span className="text-caption text-fg-3">{ago(r.created_at)}</span>
                </div>
                {r.comment && <p className="mt-2 text-control text-fg">“{r.comment}”</p>}
                <p className="mt-2 text-sm font-semibold text-fg-2">{r.customer_name}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </>
  )

  return (
    <div className="mx-auto max-w-6xl">
      <PageHeader back="/workers" title="Worker profile" />
      <DetailLayout main={main} side={side} sideFirst={false} />
    </div>
  )
}
