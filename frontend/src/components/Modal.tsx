import { X } from 'lucide-react'
import { useEffect, useId, useRef, type FormEvent, type ReactNode } from 'react'
import { FormAlert } from './form'
import { Button } from './ui'

// A native <dialog>: the browser traps focus, closes on Esc and makes the page inert.
// On a phone it sits at the bottom of the screen as a sheet, within thumb reach.

interface ModalProps {
  open: boolean
  onClose: () => void
  title: string
  children?: ReactNode
  /** While an action runs the modal cannot be dismissed. */
  busy?: boolean
}

export function Modal({ open, onClose, title, children, busy }: ModalProps) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault()
        if (!busy) onClose()
      }}
      // A click on the backdrop lands on the dialog element itself.
      onClick={(e) => e.target === e.currentTarget && !busy && onClose()}
      className="mx-0 mt-auto mb-0 max-h-[92dvh] w-full max-w-none rounded-t-3xl bg-card p-0 text-fg shadow-[0_-8px_32px_rgb(27_29_38/0.18)] backdrop:bg-panel/50 sm:m-auto sm:max-w-md sm:rounded-3xl sm:shadow-[0_16px_48px_rgb(27_29_38/0.25)]"
    >
      {open && (
        <div className="px-5 pt-5 pb-[max(1.25rem,env(safe-area-inset-bottom))] sm:px-6 sm:pb-6">
          <div className="flex items-start justify-between gap-4">
            <h2 id={titleId} className="pt-1 text-xl leading-snug font-semibold">
              {title}
            </h2>
            <button
              type="button"
              onClick={onClose}
              disabled={busy}
              aria-label="Close"
              className="-mt-1 -mr-2 grid size-11 shrink-0 place-items-center rounded-lg text-fg-3 outline-none transition-colors duration-150 hover:bg-raised hover:text-fg focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              <X size={18} strokeWidth={1.5} aria-hidden="true" />
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  )
}

interface ConfirmProps {
  open: boolean
  onClose: () => void
  title: string
  /** One short line on what follows from it, if anything. */
  body?: ReactNode
  confirmLabel: string
  cancelLabel?: string
  danger?: boolean
  busy?: boolean
  error?: string | null
  onConfirm: () => void
  /** Extra fields, such as a reason. */
  children?: ReactNode
}

/** Asks before an action that cannot be undone. */
export function ConfirmModal({
  open,
  onClose,
  title,
  body,
  confirmLabel,
  cancelLabel = 'Not now',
  danger,
  busy,
  error,
  onConfirm,
  children,
}: ConfirmProps) {
  function submit(e: FormEvent) {
    e.preventDefault()
    onConfirm()
  }
  return (
    <Modal open={open} onClose={onClose} title={title} busy={busy}>
      <form onSubmit={submit} noValidate className="mt-2 flex flex-col gap-4">
        {body && <p className="text-control text-fg-2">{body}</p>}
        {error && <FormAlert>{error}</FormAlert>}
        {children}
        <div className="mt-2 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="ghost" onClick={onClose} disabled={busy}>
            {cancelLabel}
          </Button>
          <Button type="submit" variant={danger ? 'danger' : 'primary'} busy={busy}>
            {confirmLabel}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
