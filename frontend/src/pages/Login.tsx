import { LockKeyhole, Mail } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, type Location } from 'react-router'
import { useAuth } from '../auth/useAuth'
import { AuthLayout } from '../components/AuthLayout'
import { FormAlert, linkClass, PasswordField, SubmitButton, TextField } from '../components/form'
import { ApiError } from '../lib/api'

interface LoginState {
  from?: Location
  email?: string
}

function formatWait(s: number) {
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const state = (useLocation().state ?? {}) as LoginState

  const [email, setEmail] = useState(state.email ?? '')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [throttled, setThrottled] = useState(false)
  const [busy, setBusy] = useState(false)
  // Seconds left on the login throttle (429 + Retry-After, REQ-AUTH-12).
  const [wait, setWait] = useState(0)

  useEffect(() => {
    if (wait <= 0) return
    const t = window.setTimeout(() => setWait((w) => w - 1), 1000)
    return () => window.clearTimeout(t)
  }, [wait])


  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    // Only presence is checked here: a login never hints at which part was wrong (REQ-AUTH-7).
    const found = {
      email: email.trim() ? undefined : 'Enter your e-mail address',
      password: password ? undefined : 'Enter your password',
    }
    setErrors(found)
    if (found.email || found.password) return

    setBusy(true)
    try {
      await login({ email: email.trim(), password })
      const from = state.from
      navigate(from ? `${from.pathname}${from.search}${from.hash}` : '/', { replace: true })
    } catch (err) {
      if (!(err instanceof ApiError)) throw err
      setPassword('')
      setThrottled(err.status === 429)
      if (err.status === 429) setWait(err.retryAfter ?? 60)
      setFormError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout headline="Aaj ka kaam?" gloss="What’s the job today?">
      <h2 className="text-title font-medium">Log in</h2>
      <p className="mt-2 text-sm text-fg-2">
        New to Karigar?{' '}
        <Link to="/register" className={linkClass}>
          Create an account
        </Link>
      </p>

      <form onSubmit={onSubmit} noValidate className="mt-8 flex flex-col gap-5">
        {/* The throttle message goes away by itself once the wait is over. */}
        {formError && !(throttled && wait === 0) && <FormAlert>{formError}</FormAlert>}

        <TextField
          label="E-mail"
          name="email"
          type="email"
          icon={Mail}
          required
          autoComplete="email"
          inputMode="email"
          placeholder="Enter your e-mail address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={errors.email}
          autoFocus={!state.email}
        />
        <PasswordField
          label="Password"
          name="password"
          icon={LockKeyhole}
          required
          placeholder="Enter your password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          error={errors.password}
          autoFocus={Boolean(state.email)}
        />

        <div className="pt-3">
          <SubmitButton busy={busy} disabled={wait > 0}>
            {busy ? 'Logging in' : wait > 0 ? `Try again in ${formatWait(wait)}` : 'Log in'}
          </SubmitButton>
        </div>
      </form>
    </AuthLayout>
  )
}
