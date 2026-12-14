import { Check, Eye } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Bilingual } from '../components/Bilingual'
import { FormAlert, TextAreaField, TextField } from '../components/form'
import { useToast } from '../components/Toast'
import {
  AVAILABILITY_DOT,
  Button,
  buttonClass,
  Card,
  CategoryIcon,
  ErrorState,
  PageHeader,
  Section,
  Segmented,
  Spinner,
  Stars,
} from '../components/ui'
import { both, L } from '../i18n/labels'
import { api, ApiError, errorMessage } from '../lib/api'
import { useCategories } from '../lib/catalog'
import { AVAILABILITY_LABEL } from '../lib/format'
import { useResource } from '../lib/hooks'
import type { Availability, WorkerProfile } from '../lib/types'

const AVAILABILITY_OPTIONS = (Object.keys(AVAILABILITY_LABEL) as Availability[]).map((value) => ({
  value,
  label: (
    <>
      <span aria-hidden="true" className={`size-2.5 rounded-full ${AVAILABILITY_DOT[value]}`} />
      <Bilingual label={AVAILABILITY_LABEL[value]} stacked />
    </>
  ),
}))

function AvailabilityPicker({ profile, onSaved }: { profile: WorkerProfile; onSaved: (p: WorkerProfile) => void }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)

  async function pick(availability: Availability) {
    if (availability === profile.availability) return
    setBusy(true)
    try {
      onSaved(await api.updateProfile({ availability }))
      toast(both(AVAILABILITY_LABEL[availability]))
    } catch (err) {
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <Segmented
        label="Availability"
        options={AVAILABILITY_OPTIONS}
        value={profile.availability}
        onChange={pick}
        disabled={busy}
      />
      {profile.availability === 'OFFLINE' && (
        <p className="mt-2 text-caption text-fg-3">
          <Bilingual label={L.offlineHint} stacked />
        </p>
      )}
    </div>
  )
}

const RATE_MAX = 100_000

function without<T>(record: Record<number, T>, key: number) {
  const next = { ...record }
  delete next[key]
  return next
}

function checkRate(v: string) {
  if (!v.trim()) return both(L.errRate)
  const n = Number(v)
  if (!Number.isInteger(n) || n < 1) return 'Enter a whole number of rupees'
  if (n > RATE_MAX) return 'At most Rs 100,000'
}

function TradesForm({ profile, onSaved }: { profile: WorkerProfile; onSaved: (p: WorkerProfile) => void }) {
  const toast = useToast()
  const { categories, error: catError, retry } = useCategories()
  // category_id → rate as typed; a trade is selected when it has an entry.
  const [rates, setRates] = useState<Record<number, string>>(() =>
    Object.fromEntries(profile.skills.map((s) => [s.category.category_id, String(s.hourly_rate)])),
  )
  const [errors, setErrors] = useState<Record<number, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (catError) return <ErrorState error={catError} onRetry={retry} />
  if (!categories) return <Spinner />

  const toggle = (id: number) => {
    setRates((r) => {
      const next = { ...r }
      if (id in next) delete next[id]
      else next[id] = ''
      return next
    })
    setErrors((er) => without(er, id))
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    const ids = Object.keys(rates).map(Number)
    const found: Record<number, string> = {}
    for (const id of ids) {
      const msg = checkRate(rates[id])
      if (msg) found[id] = msg
    }
    setErrors(found)
    if (Object.keys(found).length) return

    const skills = ids.map((id) => ({ category_id: id, hourly_rate: Number(rates[id]) }))
    setBusy(true)
    try {
      onSaved(await api.replaceSkills(skills))
      toast(both(L.toastTrades))
    } catch (err) {
      // Field errors come back as skills.<index>.hourly_rate: map the index to the trade.
      const mapped: Record<number, string> = {}
      let general: string | null = errorMessage(err)
      if (err instanceof ApiError) {
        for (const [key, msg] of Object.entries(err.fields)) {
          const m = /^skills\.(\d+)/.exec(key)
          if (m && skills[Number(m[1])]) mapped[skills[Number(m[1])].category_id] = msg
          else general = msg
        }
        if (Object.keys(mapped).length && Object.keys(mapped).length === Object.keys(err.fields).length) {
          general = null
        }
      }
      setErrors(mapped)
      setFormError(general)
    } finally {
      setBusy(false)
    }
  }

  const original = Object.fromEntries(profile.skills.map((s) => [s.category.category_id, String(s.hourly_rate)]))
  const dirty = JSON.stringify(rates) !== JSON.stringify(original)

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-3">
      {formError && <FormAlert>{formError}</FormAlert>}
      <ul className="flex flex-col gap-2">
        {categories.map((c) => {
          const on = c.category_id in rates
          return (
            <li
              key={c.category_id}
              className={`rounded-2xl border bg-card transition-[border-color,background-color] duration-150 ${
                on ? 'border-accent bg-accent-soft/40' : 'border-line'
              }`}
            >
              <label className="flex min-h-14 cursor-pointer items-center gap-3 px-4 py-2 has-focus-visible:ring-3 has-focus-visible:ring-accent/25 rounded-xl">
                <input type="checkbox" checked={on} onChange={() => toggle(c.category_id)} className="sr-only" />
                <span
                  className={`grid size-10 shrink-0 place-items-center rounded-full ${on ? 'bg-accent text-white' : 'bg-raised text-fg-2'}`}
                >
                  <CategoryIcon iconKey={c.icon_key} size={18} />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-control font-semibold">{c.name_en}</span>
                  <span className="block text-caption text-fg-3">{c.name_roman_urdu}</span>
                </span>
                <span
                  aria-hidden="true"
                  className={`grid size-6 shrink-0 place-items-center rounded-md border-2 transition-colors duration-150 ${
                    on ? 'border-accent bg-accent text-white' : 'border-fg-3/60'
                  }`}
                >
                  {on && <Check size={14} strokeWidth={2.5} />}
                </span>
              </label>
              {on && (
                <div className="px-4 pb-4">
                  <TextField
                    label={<Bilingual label={L.hourlyRate} />}
                    prefix="Rs"
                    inputMode="numeric"
                    placeholder="800"
                    value={rates[c.category_id]}
                    onChange={(e) => {
                      const v = e.target.value.replace(/[^\d]/g, '')
                      setRates((r) => ({ ...r, [c.category_id]: v }))
                      setErrors((er) => without(er, c.category_id))
                    }}
                    error={errors[c.category_id]}
                    className="tabular-nums"
                  />
                </div>
              )}
            </li>
          )
        })}
      </ul>
      <div className="mt-2">
        <Button type="submit" busy={busy} disabled={!dirty} className="w-full sm:w-auto">
          <Bilingual label={L.saveTrades} />
        </Button>
      </div>
    </form>
  )
}

function AboutForm({ profile, onSaved }: { profile: WorkerProfile; onSaved: (p: WorkerProfile) => void }) {
  const toast = useToast()
  const [bio, setBio] = useState(profile.bio)
  const [years, setYears] = useState(String(profile.experience_years))
  const [errors, setErrors] = useState<{ bio?: string; experience_years?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const dirty = bio.trim() !== profile.bio || years !== String(profile.experience_years)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    const n = Number(years)
    const found = {
      experience_years:
        years === '' ? 'Enter your years of experience' : !Number.isInteger(n) || n < 0 || n > 60 ? 'Enter 0 to 60' : undefined,
      bio: bio.trim().length > 500 ? 'At most 500 characters' : undefined,
    }
    setErrors(found)
    if (found.bio || found.experience_years) return

    setBusy(true)
    try {
      const saved = await api.updateProfile({ bio: bio.trim(), experience_years: n })
      onSaved(saved)
      setBio(saved.bio)
      toast(both(L.toastProfile))
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) {
        const { _: general, ...fields } = err.fields
        setErrors(fields)
        setFormError(general ?? null)
      } else {
        setFormError(errorMessage(err))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
      {formError && <FormAlert>{formError}</FormAlert>}
      <TextField
        label={<Bilingual label={L.experience} />}
        inputMode="numeric"
        value={years}
        onChange={(e) => setYears(e.target.value.replace(/[^\d]/g, '').slice(0, 2))}
        error={errors.experience_years}
        className="tabular-nums sm:max-w-40"
      />
      <TextAreaField
        label={<Bilingual label={L.aboutYou} />}
        placeholder={both(L.aboutHint)}
        value={bio}
        onChange={(e) => setBio(e.target.value)}
        error={errors.bio}
        maxLength={500}
        rows={4}
      />
      <div>
        <Button type="submit" busy={busy} disabled={!dirty} className="w-full sm:w-auto">
          <Bilingual label={L.save} />
        </Button>
      </div>
    </form>
  )
}

export default function Profile() {
  const profile = useResource(() => api.myProfile(), [])
  const p = profile.data

  if (profile.error && !p) return <ErrorState error={profile.error} onRetry={profile.reload} />
  if (!p) return <Spinner />

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        title={L.profileTitle.en}
        ur={L.profileTitle.ur}
        meta={
          <span className="inline-flex flex-wrap items-center gap-x-2 gap-y-1">
            {p.city.name} <span aria-hidden="true">·</span> <Stars rating={p.avg_rating} count={p.rating_count} />
          </span>
        }
        action={
          p.skills.length > 0 && (
            <Link to={`/workers/${p.worker_id}`} className={buttonClass('secondary', 'sm')}>
              <Eye size={16} strokeWidth={1.5} aria-hidden="true" />
              <span className="max-sm:sr-only">Public view</span>
            </Link>
          )
        }
      />

      {p.skills.length === 0 && (
        <div className="mb-2 rounded-2xl border border-info/25 bg-info-bg px-4 py-3">
          <p className="text-control font-semibold text-info">
            <Bilingual label={L.addTradeFirst} stacked />
          </p>
        </div>
      )}

      <Section title={<Bilingual label={L.availability} stacked />}>
        <AvailabilityPicker profile={p} onSaved={profile.set} />
      </Section>

      <Section title={<Bilingual label={L.trades} />}>
        <TradesForm key={p.skills.map((s) => `${s.category.category_id}:${s.hourly_rate}`).join()} profile={p} onSaved={profile.set} />
      </Section>

      <Section title={<Bilingual label={L.about} />}>
        <Card className="p-5 sm:p-6">
          <AboutForm profile={p} onSaved={profile.set} />
        </Card>
      </Section>
    </div>
  )
}
