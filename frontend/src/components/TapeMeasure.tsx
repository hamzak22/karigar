// The brand moment: a steel tape pulled out of its casing and hooked over the edge of the panel.
// Drawn to scale: 1 cm = 40 px, a tick every millimetre, decimetres printed in red as on real
// tapes. Zero sits at the hook, so the numbers count up towards the casing. Decorative only.

const CM = 40

const tick = (every: number, width: number) =>
  `repeating-linear-gradient(to left, var(--color-tape-ink) 0 ${width}px, transparent ${width}px ${every}px)`

const blade = {
  backgroundImage: [
    tick(CM, 1.5), // centimetres
    tick(CM / 2, 1), // half centimetres
    tick(CM / 10, 1), // millimetres
    'linear-gradient(to bottom, var(--color-tape), var(--color-tape-shade))',
  ].join(','),
  backgroundSize: '100% 14px, 100% 10px, 100% 6px, 100% 100%',
  backgroundPosition: 'right top',
  backgroundRepeat: 'no-repeat',
}

export function TapeMeasure({ className = '' }: { className?: string }) {
  const marks = Array.from({ length: 24 }, (_, i) => i + 1)

  return (
    <div aria-hidden="true" className={`relative flex h-16 items-end lg:h-20 lg:[&>:last-child]:-mr-1.5 ${className}`}>
      {/* Casing */}
      <div className="relative z-10 grid size-16 shrink-0 place-items-center rounded-2xl border border-white/6 bg-linear-to-b from-casing to-casing-shade shadow-[0_8px_24px_rgb(0_0_0/0.35)] lg:size-20 lg:rounded-[20px]">
        <div className="grid size-10 place-items-center rounded-full border border-white/8 lg:size-12">
          <div className="size-2.5 rounded-full bg-steel-shade" />
        </div>
        {/* blade exit slot */}
        <div className="absolute right-0 bottom-2 h-8 w-1 rounded-l-sm bg-black/40" />
      </div>

      {/* Blade */}
      <div
        className="relative -ml-1 mb-2 h-8 flex-1 overflow-hidden shadow-[0_2px_3px_rgb(0_0_0/0.35)]"
        style={blade}
      >
        {marks.map((n) => (
          <span
            key={n}
            className={`absolute top-3.5 translate-x-1/2 font-mono text-[11px] leading-4 font-medium tabular-nums ${
              n % 10 === 0 ? 'text-tape-red' : 'text-tape-ink'
            }`}
            style={{ right: n * CM }}
          >
            {n}
          </span>
        ))}
      </div>

      {/* Hook: a steel plate riveted to the blade end, bent over the panel edge */}
      <div className="relative flex h-12 w-2.5 flex-col items-center justify-center gap-4 rounded-sm bg-linear-to-r from-steel to-steel-shade shadow-[0_2px_4px_rgb(0_0_0/0.35)]">
        <span className="size-1 rounded-full bg-steel-shade ring-1 ring-black/20" />
        <span className="size-1 rounded-full bg-steel-shade ring-1 ring-black/20" />
      </div>
    </div>
  )
}

/**
 * The signature divider: a hairline with tape ticks, every 8 px with a longer one every 40 px.
 * Use it wherever a divider is needed, and nowhere else.
 */
export function TickRule({ tone = 'light', className = '' }: { tone?: 'light' | 'dark'; className?: string }) {
  const ink = tone === 'dark' ? 'rgb(236 238 245 / 0.14)' : 'rgb(27 29 38 / 0.12)'
  return (
    <div
      aria-hidden="true"
      className={`h-2 ${className}`}
      style={{
        backgroundImage: [
          `linear-gradient(${ink}, ${ink})`,
          `repeating-linear-gradient(to right, ${ink} 0 1px, transparent 1px 40px)`,
          `repeating-linear-gradient(to right, ${ink} 0 1px, transparent 1px 8px)`,
        ].join(','),
        backgroundSize: '100% 1px, 100% 8px, 100% 4px',
        backgroundPosition: 'left top',
        backgroundRepeat: 'no-repeat',
      }}
    />
  )
}
