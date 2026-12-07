import { MapPin, SearchX, Users } from 'lucide-react'
import { useSearchParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { SelectField } from '../components/form'
import {
  Avatar,
  Button,
  CategoryIcon,
  Chips,
  EmptyState,
  ErrorState,
  ListSkeleton,
  PageHeader,
  Pill,
  Row,
  RowList,
  RowTitle,
  Segmented,
  ShowMore,
  Stars,
} from '../components/ui'
import { api } from '../lib/api'
import { useCategories } from '../lib/catalog'
import { AVAILABILITY, money, plural } from '../lib/format'
import { usePaged, useResource } from '../lib/hooks'
import type { WorkerSearchItem, WorkerSearchParams, WorkerSort } from '../lib/types'

const RATINGS: { value: number; label: string }[] = [
  { value: 0, label: 'Any rating' },
  { value: 3, label: '3+' },
  { value: 4, label: '4+' },
  { value: 4.5, label: '4.5+' },
]

const SORTS: { value: WorkerSort; label: string }[] = [
  { value: 'rating', label: 'Top rated' },
  { value: 'rate', label: 'Lowest rate' },
]

/** `?city=` holds a city id, or `any`; without it the search is in the user's own city. */
const ANY_CITY = 'any'

function WorkerRow({ w, tradeId }: { w: WorkerSearchItem; tradeId: number }) {
  // With a trade filter, lead with that trade; otherwise list them all.
  const skills = tradeId
    ? [
        ...w.skills.filter((s) => s.category.category_id === tradeId),
        ...w.skills.filter((s) => s.category.category_id !== tradeId),
      ]
    : w.skills
  return (
    <Row to={`/workers/${w.worker_id}`}>
      <div className="flex items-start gap-3 sm:gap-4">
        <Avatar name={w.full_name} availability={w.availability} />
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <RowTitle>{w.full_name}</RowTitle>
            <p className="shrink-0 text-right">
              <span className="block text-caption text-fg-3">{tradeId ? 'Rate' : 'From'}</span>
              <span className="block text-control font-semibold tabular-nums">{money(w.hourly_rate, 'HOURLY')}</span>
            </p>
          </div>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-fg-2">
            <Stars rating={w.avg_rating} count={w.rating_count} />
            <span>{plural(w.experience_years, 'year')} experience</span>
            <span className="inline-flex items-center gap-1">
              <MapPin size={15} strokeWidth={1.75} aria-hidden="true" />
              {w.city.name}
            </span>
            {w.availability !== 'AVAILABLE' && <span>{AVAILABILITY[w.availability]}</span>}
          </div>
          {w.bio && <p className="mt-2 line-clamp-2 text-control text-fg">{w.bio}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            {skills.map((s) => (
              <Pill key={s.category.category_id}>
                <CategoryIcon iconKey={s.category.icon_key} size={15} />
                {s.category.name_en}
              </Pill>
            ))}
          </div>
        </div>
      </div>
    </Row>
  )
}

export default function FindWorkers() {
  const { user } = useAuth()
  const { categories } = useCategories()
  const cities = useResource(() => api.cities(), [])
  const [params, setParams] = useSearchParams()

  const tradeId = Number(params.get('trade')) || 0
  const cityParam = params.get('city')
  const anyCity = cityParam === ANY_CITY
  const cityId = anyCity ? 0 : Number(cityParam) || (user?.city.city_id ?? 0)
  const minRating = Number(params.get('rating')) || 0
  const availableOnly = params.get('available') === '1'
  const sort: WorkerSort = params.get('sort') === 'rate' ? 'rate' : 'rating'

  const query: WorkerSearchParams = {
    category_id: tradeId || undefined,
    city_id: cityId || undefined,
    min_rating: minRating || undefined,
    available_only: availableOnly,
    sort,
  }
  const workers = usePaged((page) => api.searchWorkers(query, page), [tradeId, cityId, minRating, availableOnly, sort])

  const update = (key: string, value: string | null) => {
    if (value) params.set(key, value)
    else params.delete(key)
    setParams(params, { replace: true })
  }

  const cityName = anyCity
    ? null
    : (cities.data?.find((c) => c.city_id === cityId)?.name ?? (cityId === user?.city.city_id ? user.city.name : null))
  const filtered = Boolean(tradeId || minRating || availableOnly || cityParam)

  const clear = () => setParams(new URLSearchParams(), { replace: true })

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader
        title="Find workers"
        meta={cityName ? `Skilled workers in ${cityName}` : 'Skilled workers in every city'}
      />

      <div className="mb-5 flex flex-col gap-4 rounded-2xl border border-line bg-card p-4 sm:p-5">
        <Chips
          label="Trade"
          value={tradeId}
          onChange={(v) => update('trade', v ? String(v) : null)}
          options={[
            { value: 0, label: 'All trades' },
            ...(categories ?? []).map((c) => ({
              value: c.category_id,
              label: (
                <>
                  <CategoryIcon iconKey={c.icon_key} size={16} />
                  {c.name_en}
                </>
              ),
            })),
          ]}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="City"
            value={anyCity ? ANY_CITY : String(cityId)}
            onChange={(e) =>
              update('city', e.target.value === String(user?.city.city_id) ? null : e.target.value)
            }
          >
            {!cities.data && user && <option value={user.city.city_id}>{user.city.name}</option>}
            {cities.data?.map((c) => (
              <option key={c.city_id} value={c.city_id}>
                {c.name}
              </option>
            ))}
            <option value={ANY_CITY}>All cities</option>
          </SelectField>
          <div>
            <p aria-hidden="true" className="mb-2 block text-control font-semibold text-fg">
              Sort by
            </p>
            <Segmented label="Sort by" options={SORTS} value={sort} onChange={(v) => update('sort', v === 'rate' ? v : null)} />
          </div>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <Chips
            label="Rating"
            value={minRating}
            onChange={(v) => update('rating', v ? String(v) : null)}
            options={RATINGS}
          />
          <label className="flex h-10 shrink-0 cursor-pointer items-center gap-2.5 text-control font-medium text-fg">
            <input
              type="checkbox"
              checked={availableOnly}
              onChange={(e) => update('available', e.target.checked ? '1' : null)}
              className="size-5 accent-accent"
            />
            Available now
          </label>
        </div>
      </div>

      {workers.loading ? (
        <ListSkeleton />
      ) : workers.error ? (
        <ErrorState error={workers.error} onRetry={workers.reload} />
      ) : workers.items.length === 0 ? (
        <EmptyState
          icon={filtered ? SearchX : Users}
          title="No workers match"
          body={filtered ? 'Try another trade or city, or fewer filters' : 'Workers who list a trade will show up here'}
          action={
            filtered && (
              <Button variant="secondary" onClick={clear}>
                Clear filters
              </Button>
            )
          }
        />
      ) : (
        <>
          <RowList>
            {workers.items.map((w) => (
              <WorkerRow key={w.worker_id} w={w} tradeId={tradeId} />
            ))}
          </RowList>
          <ShowMore
            hasMore={workers.hasMore}
            busy={workers.loadingMore}
            error={workers.moreError}
            onClick={workers.loadMore}
          />
        </>
      )}
    </div>
  )
}
