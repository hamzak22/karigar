import { MapPin, X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { FieldError, FormAlert, SelectField, TextAreaField, TextField } from '../components/form'
import { useToast } from '../components/Toast'
import { Avatar, Button, Card, CategoryIcon, ErrorState, PageHeader, Spinner } from '../components/ui'
import { api, ApiError, errorMessage } from '../lib/api'
import { useCategories } from '../lib/catalog'
import { useResource } from '../lib/hooks'
import type { City, JobIn } from '../lib/types'
import type { Errors } from '../lib/validation'

type Field = 'category_id' | 'title' | 'description' | 'city_id' | 'area' | 'address_detail' | 'budget'

interface Values {
  category_id: number | null
  title: string
  description: string
  city_id: string
  area: string
  address_detail: string
  budget: string
}

function validate(v: Values): Errors<Field> {
  const t = v.title.trim()
  const d = v.description.trim()
  const b = v.budget ? Number(v.budget) : null
  const e: Errors<Field> = {
    category_id: v.category_id ? undefined : 'Choose a trade',
    title: !t ? 'Enter a title' : t.length < 5 ? 'At least 5 characters' : t.length > 100 ? 'At most 100 characters' : undefined,
    description: !d
      ? 'Describe the job'
      : d.length < 10
        ? 'At least 10 characters'
        : d.length > 1000
          ? 'At most 1000 characters'
          : undefined,
    city_id: v.city_id ? undefined : 'Choose a city',
    area: !v.area.trim() ? 'Enter the area' : v.area.trim().length > 80 ? 'At most 80 characters' : undefined,
    address_detail: v.address_detail.trim().length > 200 ? 'At most 200 characters' : undefined,
    budget: b !== null && (b < 1 || b > 10_000_000) ? 'Enter Rs 1 to 10,000,000' : undefined,
  }
  return Object.fromEntries(Object.entries(e).filter(([, m]) => m)) as Errors<Field>
}

export default function PostJob() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const targetId = Number(params.get('worker')) || null

  const { categories, error: catError, retry: retryCats } = useCategories()
  const target = useResource(() => (targetId ? api.worker(targetId) : Promise.resolve(null)), [targetId])
  const [cities, setCities] = useState<City[] | null>(null)
  const [citiesError, setCitiesError] = useState<unknown>(null)
  const loadCities = () => {
    setCitiesError(null)
    api.cities().then(setCities).catch(setCitiesError)
  }
  useEffect(loadCities, [])

  const [values, setValues] = useState<Values>({
    category_id: null,
    title: '',
    description: '',
    city_id: String(user?.city.city_id ?? ''),
    area: '',
    address_detail: '',
    budget: '',
  })
  const [errors, setErrors] = useState<Errors<Field>>({})
  const [submitted, setSubmitted] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const worker = target.data
  // A direct request goes to a worker in their own city and one of their trades.
  useEffect(() => {
    if (!worker) return
    setValues((v) => ({
      ...v,
      city_id: String(worker.city.city_id),
      category_id: worker.skills.length === 1 ? worker.skills[0].category.category_id : v.category_id,
    }))
  }, [worker])

  const set = <K extends keyof Values>(field: K, value: Values[K]) => {
    const next = { ...values, [field]: value }
    setValues(next)
    if (submitted) setErrors(validate(next))
  }

  const dropTarget = () => {
    params.delete('worker')
    setParams(params, { replace: true })
    setFormError(null)
  }

  if (catError) return <ErrorState error={catError} onRetry={retryCats} />
  if (target.error) return <ErrorState error={target.error} onRetry={target.reload} />
  if (!categories || (targetId && !worker)) return <Spinner />

  const allowed = worker ? new Set(worker.skills.map((s) => s.category.category_id)) : null
  const trades = allowed ? categories.filter((c) => allowed.has(c.category_id)) : categories

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setSubmitted(true)
    setFormError(null)
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length) {
      // After the errors render, take the user to the first one.
      window.setTimeout(() => document.querySelector<HTMLElement>('[data-invalid], [aria-invalid="true"]')?.focus())
      return
    }

    const body: JobIn = {
      category_id: values.category_id!,
      title: values.title.trim(),
      description: values.description.trim(),
      city_id: Number(values.city_id),
      area: values.area.trim(),
      visibility: targetId ? 'DIRECT' : 'PUBLIC',
    }
    if (values.address_detail.trim()) body.address_detail = values.address_detail.trim()
    if (values.budget) body.budget = Number(values.budget)
    if (targetId) body.target_worker_id = targetId

    setBusy(true)
    try {
      const job = await api.postJob(body)
      toast(targetId ? 'Request sent' : 'Job posted')
      navigate(`/jobs/${job.job_id}`, { replace: true })
    } catch (err) {
      if (err instanceof ApiError && Object.keys(err.fields).length) {
        const { _: general, target_worker_id: targetMsg, ...fields } = err.fields
        setErrors(fields as Errors<Field>)
        setFormError(general ?? targetMsg ?? (Object.keys(fields).length ? null : err.message))
      } else {
        setFormError(errorMessage(err))
      }
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title={worker ? 'Send a request' : 'Post a job'} back={worker ? `/workers/${worker.worker_id}` : undefined} />

      <Card className="p-4 sm:p-8">
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
        {formError && <FormAlert>{formError}</FormAlert>}

        {worker && (
          <div className="flex items-center gap-3 rounded-2xl border border-line bg-card px-4 py-3">
            <Avatar name={worker.full_name} availability={worker.availability} />
            <div className="min-w-0 flex-1">
              <p className="text-caption text-fg-3">Request to</p>
              <p className="truncate text-control font-semibold">{worker.full_name}</p>
            </div>
            <Button variant="ghost" size="sm" icon={X} onClick={dropTarget}>
              Post to all
            </Button>
          </div>
        )}

        <fieldset>
          <legend className="mb-2 text-control font-semibold">
            Trade<span aria-hidden="true" className="ml-0.5 text-accent">*</span>
          </legend>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" data-invalid={errors.category_id ? true : undefined} tabIndex={-1}>
            {trades.map((c) => {
              const on = values.category_id === c.category_id
              return (
                <label
                  key={c.category_id}
                  className={`flex min-h-16 cursor-pointer items-center gap-2.5 rounded-2xl border bg-card px-2.5 py-3 transition-[border-color,background-color] duration-150 has-focus-visible:ring-3 has-focus-visible:ring-accent/25 ${
                    on
                      ? 'border-accent bg-accent-soft ring-1 ring-accent'
                      : errors.category_id
                        ? 'border-negative/60'
                        : 'border-line hover:border-fg-3/50'
                  }`}
                >
                  <input
                    type="radio"
                    name="category"
                    checked={on}
                    onChange={() => set('category_id', c.category_id)}
                    className="sr-only"
                  />
                  <span className={`grid size-9 shrink-0 place-items-center rounded-full ${on ? 'bg-accent text-white' : 'bg-raised text-fg-2'}`}>
                    <CategoryIcon iconKey={c.icon_key} size={20} />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-control leading-tight font-semibold">{c.name_en}</span>
                    <span className="block truncate text-caption text-fg-3">{c.name_roman_urdu}</span>
                  </span>
                </label>
              )
            })}
          </div>
          {errors.category_id && <FieldError>{errors.category_id}</FieldError>}
        </fieldset>

        <TextField
          label="Title"
          required
          placeholder="Kitchen tap leaking"
          value={values.title}
          onChange={(e) => set('title', e.target.value)}
          error={errors.title}
          maxLength={100}
        />

        <TextAreaField
          label="Details"
          required
          placeholder="What needs doing, and when"
          value={values.description}
          onChange={(e) => set('description', e.target.value)}
          error={errors.description}
          maxLength={1000}
          rows={4}
        />

        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <SelectField
              label="City"
              icon={MapPin}
              required
              value={values.city_id}
              onChange={(e) => set('city_id', e.target.value)}
              error={errors.city_id}
              disabled={!cities || Boolean(worker)}
              hint={worker ? `${worker.full_name.split(' ')[0]} works in ${worker.city.name}` : undefined}
            >
              {!cities && user && <option value={values.city_id}>{worker?.city.name ?? user.city.name}</option>}
              {cities?.map((c) => (
                <option key={c.city_id} value={c.city_id}>
                  {c.name}
                </option>
              ))}
            </SelectField>
            {Boolean(citiesError) && (
              <p className="mt-2 text-caption text-negative">
                Cities didn’t load.{' '}
                <button type="button" onClick={loadCities} className="font-medium underline underline-offset-4">
                  Try again
                </button>
              </p>
            )}
          </div>
          <TextField
            label="Area"
            required
            placeholder="F-7/2"
            value={values.area}
            onChange={(e) => set('area', e.target.value)}
            error={errors.area}
            maxLength={80}
          />
        </div>

        <TextField
          label="Address"
          placeholder="House 12, Street 30"
          hint="Only the worker you book sees this"
          value={values.address_detail}
          onChange={(e) => set('address_detail', e.target.value)}
          error={errors.address_detail}
          maxLength={200}
          autoComplete="street-address"
        />

        <TextField
          label="Budget"
          prefix="Rs"
          inputMode="numeric"
          placeholder="Optional"
          value={values.budget}
          onChange={(e) => set('budget', e.target.value.replace(/[^\d]/g, '').slice(0, 8))}
          error={errors.budget}
          className="tabular-nums"
        />

        <div className="pt-2">
          <Button type="submit" busy={busy} className="w-full sm:w-auto sm:min-w-40">
            {worker ? 'Send request' : 'Post job'}
          </Button>
        </div>
      </form>
      </Card>
    </div>
  )
}
