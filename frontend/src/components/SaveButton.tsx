import { Bookmark, BookmarkCheck } from 'lucide-react'
import { useState } from 'react'
import { L } from '../i18n/labels'
import { api, errorMessage } from '../lib/api'
import { Bilingual } from './Bilingual'
import { Button } from './ui'
import { useToast } from './Toast'

interface Props {
  jobId: number
  saved: boolean
  /** Told after the server agreed, with the new state. */
  onChange?: (saved: boolean) => void
  /** `icon`: a round button for list rows; `full`: a labelled button for the job page. */
  look?: 'icon' | 'full'
}

/** Save a job for later, or take it off the saved list (REQ-SAVE-1, 5). */
export function SaveButton({ jobId, saved: initial, onChange, look = 'icon' }: Props) {
  const toast = useToast()
  const [saved, setSaved] = useState(initial)
  const [busy, setBusy] = useState(false)

  async function toggle() {
    const next = !saved
    setBusy(true)
    setSaved(next) // shown at once; put back if the server says no
    try {
      await (next ? api.saveJob(jobId) : api.unsaveJob(jobId))
      toast(next ? 'Saved for later' : 'Removed from saved')
      onChange?.(next)
    } catch (err) {
      setSaved(!next)
      toast(errorMessage(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  const Icon = saved ? BookmarkCheck : Bookmark

  if (look === 'full') {
    return (
      <Button variant="secondary" className="w-full" icon={Icon} disabled={busy} aria-pressed={saved} onClick={toggle}>
        <Bilingual label={saved ? L.saved : L.saveForLater} />
      </Button>
    )
  }
  return (
    <button
      type="button"
      onClick={toggle}
      disabled={busy}
      aria-pressed={saved}
      aria-label={saved ? 'Saved. Remove from saved jobs' : 'Save job for later'}
      title={saved ? 'Remove from saved' : 'Save for later'}
      className={`grid size-11 place-items-center rounded-full outline-none transition-[background-color,color,transform] duration-150 focus-visible:ring-3 focus-visible:ring-accent/35 active:scale-95 disabled:cursor-wait ${
        saved ? 'bg-accent-soft text-accent hover:bg-accent-soft/70' : 'text-fg-3 hover:bg-raised hover:text-accent'
      }`}
    >
      <Icon size={22} strokeWidth={saved ? 2.25 : 1.75} aria-hidden="true" className={saved ? 'fill-accent/15' : ''} />
    </button>
  )
}
