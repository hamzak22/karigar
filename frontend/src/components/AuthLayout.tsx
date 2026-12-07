import type { ReactNode } from 'react'
import { TapeMeasure, TickRule } from './TapeMeasure'

// Trades as people say them, from seeds/catalog.sql. Categories need sign-in to fetch,
// and these change only with a re-seed.
const TRADES: [string, string][] = [
  ['Bijli mistri', 'Electrician'],
  ['Nalkay wala', 'Plumber'],
  ['Tarkhan', 'Carpenter'],
  ['AC mistri', 'AC repair'],
  ['Rang saaz', 'Painter'],
  ['Appliance mistri', 'Appliance repair'],
]

export function Wordmark({ tone = 'dark' }: { tone?: 'dark' | 'light' }) {
  return (
    <span
      className={`text-[1.375rem] leading-none font-bold tracking-tight ${tone === 'light' ? 'text-on-panel' : 'text-accent'}`}
    >
      Karigar
    </span>
  )
}

interface Props {
  /** Roman Urdu line, the screen's thesis. */
  headline: string
  /** Its English meaning. */
  gloss: string
  children: ReactNode
}

export function AuthLayout({ headline, gloss, children }: Props) {
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <aside className="relative z-10 bg-panel text-on-panel lg:sticky lg:top-0 lg:h-dvh">
        <div className="flex h-full flex-col px-6 pt-6 pb-8 sm:px-10 lg:px-12 lg:pt-10 lg:pb-10">
          <Wordmark tone="light" />

          <div className="mt-12 lg:my-auto lg:pb-8">
            <h1
              className="display text-4xl sm:text-5xl xl:text-[4rem] motion-safe:animate-rise"
            >
              {headline}
            </h1>
            <p
              className="mt-4 text-lg text-on-panel-2 motion-safe:animate-rise"
              style={{ animationDelay: '60ms' }}
            >
              {gloss}
            </p>

            {/* On desktop the tape runs to the panel edge and its hook catches it. */}
            <TapeMeasure
              className="mt-10 lg:mt-16 lg:-mr-12 motion-safe:animate-rise"
            />
          </div>

          <div className="hidden lg:block">
            <p className="text-sm text-on-panel-2">Trades on Karigar</p>
            <TickRule tone="dark" className="mt-3" />
            <ul className="mt-4 grid grid-cols-3 gap-x-6 gap-y-4">
              {TRADES.map(([urdu, english]) => (
                <li key={urdu}>
                  <span className="block text-sm font-medium">{urdu}</span>
                  <span className="mt-0.5 block text-caption text-on-panel-3">{english}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </aside>

      <main className="flex justify-center bg-card px-6 py-12 sm:px-10 lg:items-center lg:py-16">
        <div className="w-full max-w-md motion-safe:animate-rise" style={{ animationDelay: '120ms' }}>
          {children}
        </div>
      </main>
    </div>
  )
}
