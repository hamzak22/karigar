import {
  AirVent,
  ArrowLeft,
  CircleAlert,
  Droplets,
  Hammer,
  LoaderCircle,
  PaintRoller,
  SearchX,
  Star,
  WashingMachine,
  Wrench,
  Zap,
  type LucideIcon,
} from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { ApiError, errorMessage } from '../lib/api'
import type { Tone } from '../lib/format'
import type { Availability, Category } from '../lib/types'

// ---- Buttons: pills, indigo for the action that moves things forward ----

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'

const base =
  'inline-flex items-center justify-center gap-2 rounded-full font-semibold whitespace-nowrap outline-none ' +
  'transition-[background-color,border-color,color,transform] duration-150 ease-out ' +
  'focus-visible:ring-3 focus-visible:ring-accent/35 focus-visible:ring-offset-2 focus-visible:ring-offset-card ' +
  'active:scale-[0.98] disabled:cursor-not-allowed disabled:active:scale-100'

const variants: Record<Variant, string> = {
  primary: 'bg-accent text-white hover:bg-accent-hover disabled:bg-raised disabled:text-fg-3',
  secondary:
    'border-2 border-accent bg-card text-accent hover:bg-accent-soft disabled:border-line disabled:text-fg-3 disabled:hover:bg-card',
  ghost: 'text-accent hover:bg-accent-soft disabled:text-fg-3 disabled:hover:bg-transparent',
  danger: 'border-2 border-negative/40 bg-card text-negative hover:bg-negative-bg disabled:border-line disabled:text-fg-3',
}

const sizes = { md: 'h-11 px-6 text-control', sm: 'h-11 px-4 text-sm' }

export function buttonClass(variant: Variant = 'primary', size: keyof typeof sizes = 'md', extra = '') {
  return `${base} ${variants[variant]} ${sizes[size]} ${extra}`
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: keyof typeof sizes
  busy?: boolean
  icon?: LucideIcon
}

export function Button({
  variant = 'primary',
  size = 'md',
  busy,
  icon: Icon,
  disabled,
  className = '',
  children,
  type = 'button',
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={busy || disabled}
      aria-busy={busy || undefined}
      className={buttonClass(variant, size, className)}
      {...rest}
    >
      {busy ? (
        <LoaderCircle size={18} strokeWidth={2} aria-hidden="true" className="animate-spin" />
      ) : (
        Icon && <Icon size={18} strokeWidth={2} aria-hidden="true" />
      )}
      {children}
    </button>
  )
}

export const textLink =
  'font-semibold text-accent underline-offset-4 outline-none hover:underline focus-visible:underline'

// ---- Surfaces ----

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-line bg-card ${className}`}>{children}</div>
}

/** A list as one card with ruled rows, the way job boards show them. */
export function RowList({ children }: { children: ReactNode }) {
  return <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">{children}</ul>
}

const rowPad = 'px-4 py-4 sm:px-6 sm:py-5'

/**
 * One row of a RowList that is a single big tap target. `aside` holds a control of its own
 * (such as a save button) in the bottom-right corner, outside the link. Without `to`, the
 * row is plain text: for something that can no longer be opened. `footer` goes below, outside the
 * link, for controls that need room.
 */
export function Row({ to, aside, footer, children }: { to?: string; aside?: ReactNode; footer?: ReactNode; children: ReactNode }) {
  const pad = `${rowPad} ${aside ? 'pr-16 sm:pr-20' : ''}`
  return (
    <li className="relative">
      {to ? (
        <Link
          to={to}
          className={`group block outline-none transition-colors duration-150 hover:bg-page focus-visible:bg-page focus-visible:ring-3 focus-visible:ring-accent/35 focus-visible:ring-inset active:bg-raised ${pad}`}
        >
          {children}
        </Link>
      ) : (
        <div className={pad}>{children}</div>
      )}
      {aside && <div className="absolute right-3 bottom-3 sm:right-5 sm:bottom-4">{aside}</div>}
      {footer}
    </li>
  )
}

/** The title of a row: grows an underline on hover, like a link. */
export function RowTitle({ children }: { children: ReactNode }) {
  return (
    <h3 className="text-lg leading-snug font-semibold wrap-break-word text-fg decoration-accent decoration-2 underline-offset-4 group-hover:text-accent group-hover:underline">
      {children}
    </h3>
  )
}

export function Section({ title, action, children }: { title: ReactNode; action?: ReactNode; children: ReactNode }) {
  return (
    <section className="mt-8">
      <div className="mb-3 flex min-h-11 items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  )
}

/** Label and value pairs; a `wide` item takes the whole row. */
export function Facts({ items }: { items: [string, ReactNode, 'wide'?][] }) {
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-4 sm:grid-cols-3">
      {items.map(([label, value, wide]) => (
        <div key={label} className={`min-w-0 ${wide ? 'col-span-2 sm:col-span-3' : ''}`}>
          <dt className="text-caption text-fg-3">{label}</dt>
          <dd className="mt-0.5 text-control font-medium wrap-break-word">{value}</dd>
        </div>
      ))}
    </dl>
  )
}

/** Two columns from desktop up: the content, and a sidebar with the price and actions. */
export function DetailLayout({
  main,
  side,
  sideFirst = true,
}: {
  main: ReactNode
  side: ReactNode
  /** On a phone, show the sidebar before the main column (price and actions before long text). */
  sideFirst?: boolean
}) {
  return (
    <div className="flex flex-col gap-4 lg:grid lg:grid-cols-[minmax(0,1fr)_320px] lg:items-start lg:gap-6">
      <aside className={`flex flex-col gap-4 lg:sticky lg:top-24 lg:order-2 ${sideFirst ? '' : 'order-2'}`}>{side}</aside>
      <div className="min-w-0 lg:order-1">{main}</div>
    </div>
  )
}

// ---- Page furniture ----

export function PageHeader({
  title,
  ur,
  meta,
  action,
  back,
}: {
  title: string
  /** The title in Roman Urdu, on worker screens. */
  ur?: string
  meta?: ReactNode
  action?: ReactNode
  /** Show a back button; it goes to the previous screen, or here if there is none. */
  back?: string
}) {
  const navigate = useNavigate()
  return (
    <div className="mb-6">
      {back && (
        <button
          type="button"
          onClick={() => (window.history.state?.idx > 0 ? navigate(-1) : navigate(back))}
          className="-ml-3 mb-2 flex h-11 items-center gap-1.5 rounded-full px-3 text-sm font-semibold text-accent outline-none transition-colors duration-150 hover:bg-accent-soft focus-visible:ring-2 focus-visible:ring-accent"
        >
          <ArrowLeft size={18} strokeWidth={2} aria-hidden="true" />
          Back
        </button>
      )}
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-[1.625rem] leading-tight font-semibold tracking-tight wrap-break-word sm:text-title">
            {title}
            {ur && (
              <>
                {' '}
                <span lang="ur-Latn" className="block text-lg leading-snug font-medium tracking-normal text-fg-2">
                  {ur}
                </span>
              </>
            )}
          </h1>
          {meta && <div className="mt-2 text-sm text-fg-2">{meta}</div>}
        </div>
        {action && <div className="shrink-0 pt-1">{action}</div>}
      </div>
    </div>
  )
}

// ---- People ----

const TINTS = [
  'bg-av1 text-av1-ink',
  'bg-av2 text-av2-ink',
  'bg-av3 text-av3-ink',
  'bg-av4 text-av4-ink',
  'bg-av5 text-av5-ink',
]

function initials(name: string) {
  const parts = name.trim().split(/\s+/)
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
}

const AVATAR_SIZES = { sm: 'size-9 text-sm', md: 'size-12 text-base', lg: 'size-16 text-xl' }

/** Initials on a tint picked from the name, so the same person always looks the same. */
export function Avatar({
  name,
  size = 'md',
  availability,
}: {
  name: string
  size?: keyof typeof AVATAR_SIZES
  availability?: Availability
}) {
  let hash = 0
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) | 0
  return (
    <span className="relative inline-flex shrink-0">
      <span
        aria-hidden="true"
        className={`grid place-items-center rounded-full font-semibold ${AVATAR_SIZES[size]} ${TINTS[Math.abs(hash) % TINTS.length]}`}
      >
        {initials(name)}
      </span>
      {availability && (
        <span
          aria-hidden="true"
          className={`absolute right-0 bottom-0 size-3.5 rounded-full border-2 border-card ${AVAILABILITY_DOT[availability]}`}
        />
      )}
    </span>
  )
}

export const AVAILABILITY_DOT: Record<Availability, string> = {
  AVAILABLE: 'bg-positive',
  BUSY: 'bg-star',
  OFFLINE: 'bg-fg-3/50',
}

// ---- Status and tags ----

const tones: Record<Tone, string> = {
  wait: 'bg-info-bg text-info',
  active: 'bg-warning-bg text-warning',
  done: 'bg-positive-bg text-positive-ink',
  off: 'bg-raised text-fg-2',
}

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex h-7 shrink-0 items-center rounded-full px-3 text-caption font-semibold ${tones[tone]}`}
    >
      {children}
    </span>
  )
}

/** A grey tag, such as a trade on a job. */
export function Pill({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex h-8 items-center gap-1.5 rounded-full bg-raised px-3 text-caption font-medium text-fg-2">
      {children}
    </span>
  )
}

/** A trade: icon, English and Roman Urdu, always together (REQ-UI-2, REQ-CAT-5). */
export function CategoryPill({ category }: { category: Category }) {
  return (
    <Pill>
      <CategoryIcon iconKey={category.icon_key} size={15} />
      <span>
        {category.name_en} · <span lang="ur-Latn">{category.name_roman_urdu}</span>
      </span>
    </Pill>
  )
}

/** "★ 4.8 (12)": the average and the count. */
export function Stars({ rating, count }: { rating: number; count?: number }) {
  if (count === 0) return <span className="text-caption text-fg-3">No reviews yet</span>
  return (
    <span className="inline-flex items-center gap-1">
      <Star size={16} strokeWidth={0} aria-hidden="true" className="fill-star" />
      <span className="font-semibold text-fg tabular-nums">{rating.toFixed(1)}</span>
      {count !== undefined && <span className="text-fg-3">({count})</span>}
      <span className="sr-only">out of 5</span>
    </span>
  )
}

/** Five stars, filled up to the rating. */
export function StarRow({ rating, size = 16 }: { rating: number; size?: number }) {
  return (
    <span className="inline-flex items-center gap-0.5" role="img" aria-label={`${rating} out of 5`}>
      {Array.from({ length: 5 }, (_, n) => (
        <Star
          key={n}
          size={size}
          strokeWidth={n < rating ? 0 : 1.5}
          aria-hidden="true"
          className={n < rating ? 'fill-star' : 'text-fg-3/40'}
        />
      ))}
    </span>
  )
}

const CATEGORY_ICONS: Record<string, LucideIcon> = {
  zap: Zap,
  droplets: Droplets,
  hammer: Hammer,
  'air-vent': AirVent,
  'paint-roller': PaintRoller,
  'washing-machine': WashingMachine,
}

export function CategoryIcon({ iconKey, size = 16 }: { iconKey: string; size?: number }) {
  const Icon = CATEGORY_ICONS[iconKey] ?? Wrench
  return <Icon size={size} strokeWidth={1.75} aria-hidden="true" />
}

// ---- Filters ----

/** Pill filters, for narrowing a list (trade) or ordering it (sort). Scrolls on a phone. */
export function Chips<T extends string | number>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: { value: T; label: ReactNode }[]
  value: T
  onChange: (v: T) => void
}) {
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className="-mx-4 flex gap-2 overflow-x-auto px-4 py-1 [scrollbar-width:none] sm:mx-0 sm:flex-wrap sm:px-0"
    >
      {options.map((o) => {
        const on = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(o.value)}
            className={`flex h-11 shrink-0 items-center gap-1.5 rounded-full border px-4 text-sm font-medium outline-none transition-[background-color,border-color,color] duration-150 focus-visible:ring-3 focus-visible:ring-accent/35 ${
              on
                ? 'border-accent bg-accent-soft text-accent-ink'
                : 'border-line bg-card text-fg-2 hover:border-fg-3/50 hover:text-fg'
            }`}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

/** Underlined tabs over a list, for its status views. Scrolls sideways on a phone. */
export function Tabs<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: { value: T; label: string }[]
  value: T
  onChange: (v: T) => void
}) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className="-mx-4 mb-4 flex gap-1 overflow-x-auto border-b border-line px-4 [scrollbar-width:none] sm:mx-0 sm:gap-2 sm:px-0"
    >
      {options.map((o) => {
        const on = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            role="tab"
            aria-selected={on}
            onClick={() => onChange(o.value)}
            className={`relative h-12 min-w-11 shrink-0 px-3 text-control outline-none transition-colors duration-150 focus-visible:bg-accent-soft ${
              on ? 'font-semibold text-fg' : 'font-medium text-fg-3 hover:text-fg'
            }`}
          >
            {o.label}
            <span
              aria-hidden="true"
              className={`absolute inset-x-2 -bottom-px h-[3px] rounded-full transition-colors duration-150 ${
                on ? 'bg-accent' : 'bg-transparent'
              }`}
            />
          </button>
        )
      })}
    </div>
  )
}

/** Two or three choices side by side, like a toggle. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  disabled,
}: {
  label: string
  options: { value: T; label: ReactNode }[]
  value: T | null
  onChange: (v: T) => void
  disabled?: boolean
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex rounded-[1.75rem] border border-line bg-raised p-1">
      {options.map((o) => {
        const on = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={on}
            disabled={disabled}
            onClick={() => onChange(o.value)}
            className={`flex min-h-11 flex-1 items-center justify-center gap-2 rounded-full px-2 py-1 text-sm font-semibold outline-none transition-[background-color,color,box-shadow] duration-150 focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed ${
              on ? 'bg-card text-fg shadow-[0_1px_3px_rgb(27_29_38/0.15)]' : 'text-fg-3 hover:text-fg'
            }`}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

// ---- Loading, empty and error states ----

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex justify-center py-20 text-accent">
      <LoaderCircle size={28} strokeWidth={2} aria-hidden="true" className="animate-spin" />
      <span className="sr-only">{label}</span>
    </div>
  )
}

/** The shape of a list while it loads. */
export function ListSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="divide-y divide-line rounded-2xl border border-line bg-card">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="animate-pulse px-4 py-5 sm:px-6">
          <div className="h-3 w-24 rounded-full bg-raised" />
          <div className="mt-3 h-5 w-3/4 rounded-full bg-raised" />
          <div className="mt-3 h-3 w-full rounded-full bg-raised" />
          <div className="mt-4 flex gap-2">
            <div className="h-7 w-24 rounded-full bg-raised" />
            <div className="h-7 w-20 rounded-full bg-raised" />
          </div>
        </div>
      ))}
    </div>
  )
}

export function EmptyState({
  icon: Icon,
  title,
  body,
  action,
}: {
  icon?: LucideIcon
  title: string
  body?: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center rounded-2xl border border-line bg-card px-6 py-12 text-center">
      {Icon && (
        <span className="mb-4 grid size-14 place-items-center rounded-full bg-accent-soft text-accent">
          <Icon size={26} strokeWidth={1.75} aria-hidden="true" />
        </span>
      )}
      <p className="text-lg font-semibold">{title}</p>
      {body && <p className="mt-1 max-w-sm text-sm text-fg-2">{body}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  )
}

/** A failed load: the server's message, and a retry unless the thing does not exist. */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const missing = error instanceof ApiError && error.status === 404
  const Icon = missing ? SearchX : CircleAlert
  return (
    <div role="alert" className="flex flex-col items-center rounded-2xl border border-line bg-card px-6 py-12 text-center">
      <span
        className={`mb-4 grid size-14 place-items-center rounded-full ${missing ? 'bg-raised text-fg-2' : 'bg-negative-bg text-negative'}`}
      >
        <Icon size={26} strokeWidth={1.75} aria-hidden="true" />
      </span>
      <p className="max-w-sm text-control font-medium text-fg">{errorMessage(error)}</p>
      {missing ? (
        <Link to="/" className={buttonClass('secondary', 'md', 'mt-5')}>
          Go home
        </Link>
      ) : (
        onRetry && (
          <Button variant="secondary" className="mt-5" onClick={onRetry}>
            Try again
          </Button>
        )
      )}
    </div>
  )
}

/** The foot of a paginated list. */
export function ShowMore({
  hasMore,
  busy,
  error,
  onClick,
}: {
  hasMore: boolean
  busy: boolean
  error: unknown
  onClick: () => void
}) {
  if (!hasMore) return null
  return (
    <div className="mt-4 flex flex-col items-center gap-2">
      {Boolean(error) && <p className="text-caption text-negative">{errorMessage(error)}</p>}
      <Button variant="secondary" busy={busy} onClick={onClick} className="w-full sm:w-auto">
        {error ? 'Try again' : 'Show more'}
      </Button>
    </div>
  )
}
