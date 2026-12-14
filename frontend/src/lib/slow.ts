// Counts requests that have been waiting longer than SLOW_AFTER_MS. Render's free tier sleeps
// when idle and the first request can take up to a minute (NFR-PERF-3), so the app says why.

const SLOW_AFTER_MS = 3000

let slow = 0
const listeners = new Set<() => void>()

function change(by: number) {
  slow += by
  listeners.forEach((l) => l())
}

/** Call when a request starts; call the returned function once it has settled. */
export function trackRequest(): () => void {
  let counted = false
  const timer = window.setTimeout(() => {
    counted = true
    change(1)
  }, SLOW_AFTER_MS)
  return () => {
    window.clearTimeout(timer)
    if (counted) change(-1)
  }
}

export function subscribeSlow(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export const isSlow = () => slow > 0
