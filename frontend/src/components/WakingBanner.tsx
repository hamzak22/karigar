import { LoaderCircle } from 'lucide-react'
import { useSyncExternalStore } from 'react'
import { isSlow, subscribeSlow } from '../lib/slow'

/** Explains a long wait while the server starts up (NFR-PERF-3). */
export function WakingBanner() {
  const slow = useSyncExternalStore(subscribeSlow, isSlow)
  return (
    // The live region is always there, so screen readers announce the text when it appears.
    <div role="status" className="pointer-events-none fixed inset-x-0 top-0 z-50 flex justify-center">
      {slow && (
        <p className="flex w-full items-center justify-center gap-2 bg-panel px-4 pt-[calc(0.625rem+env(safe-area-inset-top))] pb-2.5 text-sm text-on-panel">
          <LoaderCircle size={16} strokeWidth={2} aria-hidden="true" className="shrink-0 motion-safe:animate-spin" />
          Waking up the server, this can take up to a minute
        </p>
      )}
    </div>
  )
}
