import { ChevronDown, CircleAlert, Eye, EyeOff, LoaderCircle, type LucideIcon } from 'lucide-react'
import {
  useId,
  useState,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react'

// Controls are 44 px tall with an 8 px radius and a light hairline that darkens on hover and
// turns indigo on focus. Input text is 16 px so phones don't zoom on focus.
const control =
  'block h-12 w-full rounded-lg border bg-card text-base text-fg placeholder:text-fg-3/80 ' +
  'outline-none transition-[border-color,box-shadow] duration-150 ease-out ' +
  'focus:border-accent focus:ring-3 focus:ring-accent/15 ' +
  'disabled:cursor-not-allowed disabled:bg-raised disabled:text-fg-3'

function borderFor(error?: string) {
  return error
    ? 'border-negative/60 focus:border-negative focus:ring-negative/12'
    : 'border-fg-3/45 hover:border-fg-2'
}

/** Left padding makes room for the leading icon: 12 px inset + 16 px icon + 12 px gap. */
const padding = (icon?: LucideIcon) => (icon ? 'pl-10' : 'pl-3')

export const linkClass =
  'font-medium text-accent underline decoration-accent/30 underline-offset-4 transition-colors duration-150 hover:decoration-accent'

interface FieldShellProps {
  id: string
  label: string
  required?: boolean
  hint?: string
  error?: string
  children: ReactNode
}

function FieldShell({ id, label, required, hint, error, children }: FieldShellProps) {
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-control font-semibold text-fg">
        {label}
        {required && (
          <span aria-hidden="true" className="ml-0.5 text-accent">
            *
          </span>
        )}
      </label>
      {children}
      {error ? (
        <FieldError id={`${id}-msg`}>{error}</FieldError>
      ) : hint ? (
        <FieldHint id={`${id}-msg`}>{hint}</FieldHint>
      ) : null}
    </div>
  )
}

export function FieldError({ id, children }: { id?: string; children: ReactNode }) {
  return (
    <p id={id} className="mt-2 flex items-start gap-1.5 text-caption font-medium text-negative">
      <CircleAlert size={16} strokeWidth={2} aria-hidden="true" className="mt-0.5 shrink-0" />
      {children}
    </p>
  )
}

export function FieldHint({ id, children }: { id?: string; children: ReactNode }) {
  return (
    <p id={id} className="mt-2 text-caption text-fg-2">
      {children}
    </p>
  )
}

/** The leading icon inside a control: 16 px, muted, turns indigo while the field has focus. */
function LeadingIcon({ icon: Icon }: { icon?: LucideIcon }) {
  if (!Icon) return null
  return (
    <Icon
      size={16}
      strokeWidth={1.5}
      aria-hidden="true"
      className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-fg-3 transition-colors duration-150 group-focus-within:text-accent"
    />
  )
}

type FieldProps = {
  label: string
  hint?: string
  error?: string
  /** A lucide icon shown at the start of the control. */
  icon?: LucideIcon
  /** A short unit shown at the start instead of an icon, such as "Rs". */
  prefix?: string
}

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & FieldProps

function describedBy(id: string, error?: string, hint?: string) {
  return error || hint ? `${id}-msg` : undefined
}

export function TextField({ label, hint, error, icon, prefix, required, className = '', ...rest }: TextFieldProps) {
  const id = useId()
  return (
    <FieldShell id={id} label={label} required={required} hint={hint} error={error}>
      <div className="group relative">
        <LeadingIcon icon={icon} />
        {prefix && (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-base font-medium text-fg-2"
          >
            {prefix}
          </span>
        )}
        <input
          id={id}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(id, error, hint)}
          className={`${control} ${borderFor(error)} ${prefix ? 'pl-11' : padding(icon)} pr-3 ${className}`}
          {...rest}
        />
      </div>
    </FieldShell>
  )
}

export function PasswordField({ label, hint, error, icon, prefix: _prefix, required, ...rest }: TextFieldProps) {
  const id = useId()
  const [shown, setShown] = useState(false)
  const Toggle = shown ? EyeOff : Eye
  return (
    <FieldShell id={id} label={label} required={required} hint={hint} error={error}>
      <div className="group relative">
        <LeadingIcon icon={icon} />
        <input
          id={id}
          type={shown ? 'text' : 'password'}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(id, error, hint)}
          className={`${control} ${borderFor(error)} ${padding(icon)} pr-12`}
          {...rest}
        />
        {/* 6 px from the control's edge, so its radius is 8 - 6 = 2, rounded up to the 4 px floor */}
        <button
          type="button"
          onClick={() => setShown((s) => !s)}
          aria-label={shown ? 'Hide password' : 'Show password'}
          aria-controls={id}
          className="absolute top-1/2 right-1.5 grid size-8 -translate-y-1/2 place-items-center rounded text-fg-3 outline-none transition-colors duration-150 hover:bg-raised hover:text-fg-2 focus-visible:ring-2 focus-visible:ring-accent"
        >
          <Toggle size={16} strokeWidth={1.5} aria-hidden="true" />
        </button>
      </div>
    </FieldShell>
  )
}

type SelectFieldProps = SelectHTMLAttributes<HTMLSelectElement> & FieldProps

export function SelectField({ label, hint, error, icon, prefix: _prefix, required, children, className = '', ...rest }: SelectFieldProps) {
  const id = useId()
  return (
    <FieldShell id={id} label={label} required={required} hint={hint} error={error}>
      <div className="group relative">
        <LeadingIcon icon={icon} />
        <select
          id={id}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(id, error, hint)}
          className={`${control} ${borderFor(error)} ${padding(icon)} appearance-none pr-10 ${className}`}
          {...rest}
        >
          {children}
        </select>
        <ChevronDown
          size={16}
          strokeWidth={1.5}
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-fg-3"
        />
      </div>
    </FieldShell>
  )
}

type TextAreaFieldProps = TextareaHTMLAttributes<HTMLTextAreaElement> &
  Omit<FieldProps, 'icon' | 'prefix'> & {
    /** Shows a live character count against this limit. */
    maxLength?: number
  }

export function TextAreaField({ label, hint, error, required, maxLength, value, className = '', ...rest }: TextAreaFieldProps) {
  const id = useId()
  const length = typeof value === 'string' ? value.length : 0
  return (
    <FieldShell id={id} label={label} required={required} hint={hint} error={error}>
      <textarea
        id={id}
        required={required}
        maxLength={maxLength}
        value={value}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, error, hint)}
        className={`${control} ${borderFor(error)} h-auto min-h-24 resize-y px-3 py-2.5 leading-6 ${className}`}
        {...rest}
      />
      {maxLength && (
        <p aria-hidden="true" className="mt-1 text-right text-caption text-fg-3 tabular-nums">
          {length}/{maxLength}
        </p>
      )}
    </FieldShell>
  )
}

export function SubmitButton({
  children,
  busy,
  disabled,
}: {
  children: ReactNode
  busy?: boolean
  disabled?: boolean
}) {
  return (
    <button
      type="submit"
      disabled={busy || disabled}
      aria-busy={busy || undefined}
      className="flex h-12 w-full items-center justify-center gap-2 rounded-full bg-accent px-6 text-control font-semibold text-white tabular-nums outline-none transition-[background-color,transform] duration-150 ease-out hover:bg-accent-hover focus-visible:ring-3 focus-visible:ring-accent/30 focus-visible:ring-offset-2 focus-visible:ring-offset-page active:scale-[0.98] disabled:cursor-not-allowed disabled:bg-raised disabled:text-fg-2 disabled:active:scale-100"
    >
      {busy && <LoaderCircle size={16} strokeWidth={1.5} aria-hidden="true" className="animate-spin" />}
      {children}
    </button>
  )
}

/** A form-level message: what went wrong and what to do. */
export function FormAlert({ children }: { children: ReactNode }) {
  return (
    <div
      role="alert"
      className="flex gap-2.5 rounded-xl border border-negative/25 bg-negative-bg px-4 py-3 text-sm font-medium text-negative"
    >
      <CircleAlert size={18} strokeWidth={2} aria-hidden="true" className="mt-0.5 shrink-0" />
      <div>{children}</div>
    </div>
  )
}
