import { CircleAlert, CircleCheck } from 'lucide-react'
import { createContext, use, useCallback, useRef, useState, type ReactNode } from 'react'

// Short confirmations after an action ("Bid sent"), and errors from actions that have no
// form to show them in. One at a time; each stays 4 seconds.

type Tone = 'ok' | 'error'
type Toast = { id: number; text: string; tone: Tone }

const ToastContext = createContext<((text: string, tone?: Tone) => void) | null>(null)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<Toast | null>(null)
  const timer = useRef<number | undefined>(undefined)
  const seq = useRef(0)

  const show = useCallback((text: string, tone: Tone = 'ok') => {
    window.clearTimeout(timer.current)
    setToast({ id: ++seq.current, text, tone })
    timer.current = window.setTimeout(() => setToast(null), 4000)
  }, [])

  const Icon = toast?.tone === 'error' ? CircleAlert : CircleCheck

  return (
    <ToastContext value={show}>
      {children}
      {/* Above the bottom tab bar on phones. */}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-50 flex justify-center px-4 md:bottom-6"
      >
        {toast && (
          <div
            key={toast.id}
            role={toast.tone === 'error' ? 'alert' : 'status'}
            className="pointer-events-auto flex max-w-sm items-start gap-2 rounded-xl bg-panel px-4 py-3 text-sm text-on-panel shadow-[0_8px_24px_rgb(27_29_38/0.25)] motion-safe:animate-rise"
          >
            <Icon
              size={16}
              strokeWidth={1.5}
              aria-hidden="true"
              className={`mt-0.5 shrink-0 ${toast.tone === 'error' ? 'text-on-panel-negative' : 'text-on-panel-positive'}`}
            />
            {toast.text}
          </div>
        )}
      </div>
    </ToastContext>
  )
}

export function useToast() {
  const ctx = use(ToastContext)
  if (!ctx) throw new Error('useToast must be used inside <ToastProvider>')
  return ctx
}
