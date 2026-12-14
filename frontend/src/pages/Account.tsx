import { ChevronRight, LifeBuoy, LogOut, MapPin, Wrench, type LucideIcon } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { FormAlert, SelectField } from '../components/form'
import { useToast } from '../components/Toast'
import { Avatar, Button, Card, Facts, PageHeader, Section } from '../components/ui'
import { api, ApiError, errorMessage } from '../lib/api'
import { phone } from '../lib/format'
import type { City } from '../lib/types'

function CityForm() {
  const { user, setUser } = useAuth()
  const toast = useToast()
  const [cities, setCities] = useState<City[] | null>(null)
  const [citiesError, setCitiesError] = useState<unknown>(null)
  const [cityId, setCityId] = useState(String(user?.city.city_id ?? ''))
  const [error, setError] = useState<string | null>(null)
  const [fieldError, setFieldError] = useState<string | undefined>()
  const [busy, setBusy] = useState(false)

  const loadCities = () => {
    setCitiesError(null)
    api.cities().then(setCities).catch(setCitiesError)
  }
  useEffect(loadCities, [])

  if (!user) return null
  const changed = cityId !== String(user.city.city_id)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!changed) return
    setBusy(true)
    setError(null)
    setFieldError(undefined)
    try {
      const updated = await api.updateAccount({ city_id: Number(cityId) })
      setUser(updated)
      toast(`City changed to ${updated.city.name}`)
    } catch (err) {
      if (err instanceof ApiError && (err.fields.city_id || err.code === 'UNKNOWN_CITY')) {
        setFieldError(err.fields.city_id ?? err.message)
      } else {
        setError(errorMessage(err))
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {error && <FormAlert>{error}</FormAlert>}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <SelectField
            label="Home city"
            icon={MapPin}
            value={cityId}
            onChange={(e) => {
              setCityId(e.target.value)
              setFieldError(undefined)
              setError(null)
            }}
            error={fieldError}
            disabled={!cities}
          >
            {!cities && <option value={user.city.city_id}>{user.city.name}</option>}
            {cities?.map((c) => (
              <option key={c.city_id} value={c.city_id}>
                {c.name}
              </option>
            ))}
          </SelectField>
        </div>
        <Button type="submit" busy={busy} disabled={!changed} className={fieldError ? 'sm:mb-7' : ''}>
          Save
        </Button>
      </div>
      {Boolean(citiesError) && (
        <p className="text-caption text-negative">
          Cities didn’t load.{' '}
          <button type="button" onClick={loadCities} className="font-medium underline underline-offset-4">
            Try again
          </button>
        </p>
      )}
      {user.is_worker && <p className="text-caption text-fg-3">You get jobs in this city</p>}
    </form>
  )
}

/** A whole-card link to another screen, with an icon and a chevron. */
function LinkRow({ to, icon: Icon, label }: { to: string; icon: LucideIcon; label: string }) {
  return (
    <Link
      to={to}
      className="group flex items-center gap-3 rounded-2xl border border-line bg-card p-4 outline-none transition-colors duration-150 hover:bg-page focus-visible:ring-3 focus-visible:ring-accent/35 sm:p-5"
    >
      <span className="grid size-10 place-items-center rounded-full bg-accent-soft text-accent">
        <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
      </span>
      <span className="flex-1 text-control font-semibold group-hover:text-accent">{label}</span>
      <ChevronRight size={20} strokeWidth={2} aria-hidden="true" className="text-fg-3" />
    </Link>
  )
}

function WorkerMode() {
  const { user, enableWorker, setSide } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (user?.is_worker) {
    return <LinkRow to="/profile" icon={Wrench} label="Worker profile" />
  }

  async function turnOn() {
    setBusy(true)
    setError(null)
    try {
      await enableWorker()
      setSide('WORKER')
      toast('Worker mode is on. Add your trades')
      navigate('/profile')
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <Card className="p-4 sm:p-5">
      <p className="text-lg font-semibold">Work on Karigar</p>
      <p className="mt-1 text-sm text-fg-2">Get jobs in your trade and send your price</p>
      {error && (
        <div className="mt-4">
          <FormAlert>{error}</FormAlert>
        </div>
      )}
      <Button icon={Wrench} busy={busy} onClick={turnOn} className="mt-4 w-full sm:w-auto">
        Turn on worker mode
      </Button>
    </Card>
  )
}

export default function Account() {
  const { user, logout } = useAuth()
  if (!user) return null

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="Account" />

      <Card className="p-5 sm:p-6">
        <div className="flex items-center gap-4">
          <Avatar name={user.full_name} size="lg" />
          <div className="min-w-0">
            <p className="text-xl font-semibold">{user.full_name}</p>
            <p className="text-sm text-fg-2">{user.is_worker ? 'Hiring and working' : 'Hiring'} · {user.city.name}</p>
          </div>
        </div>
        <div className="mt-5 border-t border-line pt-5">
          <Facts
            items={[
              ['E-mail', user.email, 'wide'],
              ['Mobile', <span key="mobile" className="tabular-nums">{phone(user.phone)}</span>],
            ]}
          />
        </div>
      </Card>

      <Section title="City">
        <Card className="p-5 sm:p-6">
          <CityForm />
        </Card>
      </Section>

      <Section title="Worker mode">
        <WorkerMode />
      </Section>

      <Section title="Help">
        <LinkRow to="/help" icon={LifeBuoy} label="Help & support" />
      </Section>

      <div className="mt-10">
        <Button variant="secondary" icon={LogOut} onClick={logout} className="w-full sm:w-auto">
          Log out
        </Button>
      </div>
    </div>
  )
}
