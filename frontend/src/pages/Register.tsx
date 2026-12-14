import { House, LockKeyhole, Mail, MapPin, Phone, UserRound, Wrench, type LucideIcon } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { AuthLayout } from '../components/AuthLayout'
import {
  FieldError,
  FieldHint,
  FormAlert,
  linkClass,
  PasswordField,
  SelectField,
  SubmitButton,
  TextField,
} from '../components/form'
import { both, L } from '../i18n/labels'
import { api, ApiError } from '../lib/api'
import type { City, Role } from '../lib/types'
import {
  checkEmail,
  checkName,
  checkPassword,
  checkPhone,
  cleanPhone,
  type Errors,
} from '../lib/validation'

type Field = 'full_name' | 'email' | 'phone' | 'password' | 'city_id' | 'role'

interface Values {
  full_name: string
  email: string
  phone: string
  password: string
  city_id: string
  role: Role | ''
}

function validate(v: Values): Errors<Field> {
  const e: Errors<Field> = {
    full_name: checkName(v.full_name),
    email: checkEmail(v.email),
    phone: checkPhone(v.phone),
    password: checkPassword(v.password),
    city_id: v.city_id ? undefined : 'Choose your city',
    role: v.role ? undefined : 'Choose how you will use Karigar',
  }
  return Object.fromEntries(Object.entries(e).filter(([, m]) => m)) as Errors<Field>
}

const ROLES: { value: Role; title: string; body: string; Icon: LucideIcon }[] = [
  {
    value: 'CUSTOMER',
    title: 'I need work done',
    body: 'Post a job and compare bids from workers near you',
    Icon: House,
  },
  {
    value: 'WORKER',
    title: both(L.iDoTheWork),
    body: 'See jobs in your trade and city and send your price',
    Icon: Wrench,
  },
]

export default function Register() {
  const { register } = useAuth()
  const [values, setValues] = useState<Values>({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    city_id: '',
    role: '',
  })
  const [errors, setErrors] = useState<Errors<Field>>({})
  const [submitted, setSubmitted] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [emailTaken, setEmailTaken] = useState(false)
  const [busy, setBusy] = useState(false)

  const [cities, setCities] = useState<City[] | null>(null)
  const [citiesFailed, setCitiesFailed] = useState(false)

  const fetchCities = () =>
    api
      .cities()
      .then(setCities)
      .catch(() => setCitiesFailed(true))
  const loadCities = () => {
    setCitiesFailed(false)
    fetchCities()
  }
  useEffect(() => {
    fetchCities()
  }, [])

  const set = (field: Field) => (value: string) => {
    const next = { ...values, [field]: value }
    setValues(next)
    // After the first submit, re-check as the user types so errors clear as soon as they're fixed.
    if (submitted) setErrors(validate(next))
    if (field === 'email') setEmailTaken(false)
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setSubmitted(true)
    setFormError(null)
    setEmailTaken(false)
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length) return

    setBusy(true)
    try {
      await register({
        full_name: values.full_name.trim(),
        email: values.email.trim(),
        phone: cleanPhone(values.phone),
        password: values.password,
        city_id: Number(values.city_id),
        role: values.role as Role,
      })
      // The guard sends the now signed-in user on to the home screen.
    } catch (err) {
      if (!(err instanceof ApiError)) throw err
      if (err.code === 'EMAIL_TAKEN') {
        setEmailTaken(true)
        setErrors({ email: err.message })
      } else if (err.code === 'UNKNOWN_CITY') {
        setErrors({ city_id: err.message })
        loadCities()
      } else if (Object.keys(err.fields).length) {
        const { _: general, ...fields } = err.fields
        setErrors(fields as Errors<Field>)
        setFormError(general ?? null)
      } else {
        setFormError(err.message)
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout headline="Kaam ho jayega" gloss="The job will get done">
      <h2 className="text-title font-medium">Create your account</h2>
      <p className="mt-2 text-sm text-fg-2">
        Already on Karigar?{' '}
        <Link to="/login" className={linkClass}>
          Log in
        </Link>
      </p>

      <form onSubmit={onSubmit} noValidate className="mt-8 flex flex-col gap-5">
        {formError && <FormAlert>{formError}</FormAlert>}

        <fieldset>
          <legend className="mb-2 text-control font-semibold">
            How will you use Karigar?<span aria-hidden="true" className="ml-0.5 text-accent">*</span>
          </legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {ROLES.map(({ value, title, body, Icon }) => {
              const selected = values.role === value
              return (
                <label
                  key={value}
                  className={`relative flex cursor-pointer flex-col rounded-xl border p-4 transition-[border-color,background-color] duration-150 ease-out has-focus-visible:ring-3 has-focus-visible:ring-accent/25 ${
                    selected
                      ? 'border-accent bg-card ring-1 ring-accent'
                      : errors.role
                        ? 'border-negative/60 bg-card'
                        : 'border-line bg-card hover:border-fg-3/50'
                  }`}
                >
                  <input
                    type="radio"
                    name="role"
                    value={value}
                    checked={selected}
                    onChange={() => set('role')(value)}
                    aria-describedby={errors.role ? 'role-msg' : undefined}
                    className="sr-only"
                  />
                  <span className="flex items-center justify-between">
                    <Icon size={18} strokeWidth={1.5} aria-hidden="true" className="text-fg-2" />
                    {/* radio mark */}
                    <span
                      aria-hidden="true"
                      className={`grid size-4 place-items-center rounded-full border transition-colors duration-150 ${
                        selected ? 'border-accent' : 'border-fg/30'
                      }`}
                    >
                      <span
                        className={`size-2 rounded-full bg-accent transition-opacity duration-150 ${
                          selected ? 'opacity-100' : 'opacity-0'
                        }`}
                      />
                    </span>
                  </span>
                  <span className="mt-3 text-control font-medium">{title}</span>
                  <span className="mt-1 text-caption text-fg-2">{body}</span>
                </label>
              )
            })}
          </div>
          {errors.role ? (
            <FieldError id="role-msg">{errors.role}</FieldError>
          ) : (
            <FieldHint>This only sets where you start. You can do both later.</FieldHint>
          )}
        </fieldset>

        <TextField
          label="Full name"
          name="full_name"
          icon={UserRound}
          required
          placeholder="Enter your full name"
          autoComplete="name"
          value={values.full_name}
          onChange={(e) => set('full_name')(e.target.value)}
          error={errors.full_name}
          maxLength={100}
        />

        <div>
          <TextField
            label="E-mail"
            name="email"
            type="email"
            icon={Mail}
            required
            autoComplete="email"
            inputMode="email"
            placeholder="Enter your e-mail address"
            value={values.email}
            onChange={(e) => set('email')(e.target.value)}
            error={errors.email}
            maxLength={120}
          />
          {emailTaken && (
            <p className="mt-1 text-caption">
              <Link to="/login" state={{ email: values.email.trim() }} className={linkClass}>
                Log in with this e-mail
              </Link>
            </p>
          )}
        </div>

        <div className="grid gap-5 sm:grid-cols-2">
          <TextField
            label="Mobile number"
            name="phone"
            type="tel"
            icon={Phone}
            required
            autoComplete="tel"
            inputMode="tel"
            placeholder="0300 1234567"
            value={values.phone}
            onChange={(e) => set('phone')(e.target.value)}
            error={errors.phone}
            className="tabular-nums"
          />
          <div>
            <SelectField
              label="City"
              name="city_id"
              icon={MapPin}
              required
              value={values.city_id}
              onChange={(e) => set('city_id')(e.target.value)}
              error={errors.city_id}
              disabled={!cities}
            >
              <option value="" disabled>
                {cities ? 'Choose a city' : citiesFailed ? 'Not loaded' : 'Loading cities'}
              </option>
              {cities?.map((c) => (
                <option key={c.city_id} value={c.city_id}>
                  {c.name}
                </option>
              ))}
            </SelectField>
            {citiesFailed && (
              <p className="mt-2 text-caption text-negative">
                Cities didn’t load.{' '}
                <button type="button" onClick={loadCities} className="font-medium underline underline-offset-4">
                  Try again
                </button>
              </p>
            )}
          </div>
        </div>

        <PasswordField
          label="Password"
          name="password"
          icon={LockKeyhole}
          required
          placeholder="Create a password"
          autoComplete="new-password"
          value={values.password}
          onChange={(e) => set('password')(e.target.value)}
          error={errors.password}
          hint="At least 8 characters, with a letter and a number"
          maxLength={128}
        />

        <div className="pt-3">
          <SubmitButton busy={busy}>{busy ? 'Creating account' : 'Create account'}</SubmitButton>
        </div>
      </form>
    </AuthLayout>
  )
}
