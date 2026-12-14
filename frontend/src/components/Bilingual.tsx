import type { Label } from '../i18n/labels'

/**
 * A worker-screen label in English and Roman Urdu. On one line by default ("Send bid · Bid
 * bhejein"); `stacked` puts the Roman Urdu on its own line, for tight or large text.
 */
export function Bilingual({ label, stacked }: { label: Label; stacked?: boolean }) {
  if (stacked) {
    return (
      <span className="block">
        {label.en}{' '}
        <span lang="ur-Latn" className="block text-[0.9375em] leading-snug font-medium">
          {label.ur}
        </span>
      </span>
    )
  }
  return (
    <span>
      {label.en} · <span lang="ur-Latn">{label.ur}</span>
    </span>
  )
}
