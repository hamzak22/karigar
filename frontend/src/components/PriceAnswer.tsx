import { useState } from 'react'
import { both, L } from '../i18n/labels'
import { api, ApiError, errorMessage } from '../lib/api'
import { money } from '../lib/format'
import type { MyBid, PriceAnswerIn } from '../lib/types'
import { Bilingual } from './Bilingual'
import { TextField } from './form'
import { ConfirmModal } from './Modal'
import { useToast } from './Toast'
import { Button } from './ui'

/** The customer asked for less: agree, name a price in between, or keep yours. */
export function PriceAnswer({ bid, onDone }: { bid: MyBid; onDone: () => void }) {
  const toast = useToast()
  const [open, setOpen] = useState<'AGREED' | 'NEW_PRICE' | null>(null)
  const [amount, setAmount] = useState('')
  const [fieldError, setFieldError] = useState<string | undefined>()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<PriceAnswerIn['answer'] | null>(null)

  const request = bid.price_request
  if (!request) return null
  const asked = money(request.asked, bid.fee_type)
  const mine = money(bid.amount, bid.fee_type)
  // With nothing in between, there is no other price to name.
  const roomBetween = bid.amount - request.asked > 1

  async function answer(data: PriceAnswerIn) {
    setBusy(data.answer)
    setError(null)
    try {
      await api.answerPrice(bid.bid_id, data)
      setOpen(null)
      toast(both(L.answerSent))
      onDone()
    } catch (err) {
      if (err instanceof ApiError && err.fields.amount) {
        setFieldError(err.fields.amount)
      } else if (err instanceof ApiError && err.status === 409) {
        // Booked, declined or answered meanwhile: the list shows how it stands now.
        setOpen(null)
        toast(errorMessage(err), 'error')
        onDone()
      } else if (data.answer === 'KEPT') {
        toast(errorMessage(err), 'error')
      } else {
        setError(errorMessage(err))
      }
    } finally {
      setBusy(null)
    }
  }

  function sendNewPrice() {
    const n = Number(amount)
    if (!amount) return setFieldError(both(L.errPrice))
    if (n <= request!.asked || n >= bid.amount) {
      return setFieldError(`${both(L.errBetween)}: ${money(request!.asked)} – ${money(bid.amount)}`)
    }
    void answer({ answer: 'NEW_PRICE', amount: n })
  }

  const show = (what: 'AGREED' | 'NEW_PRICE') => {
    setError(null)
    setFieldError(undefined)
    setAmount('')
    setOpen(what)
  }

  return (
    <div className="mx-4 mb-4 rounded-xl bg-page p-4 sm:mx-6 sm:mb-5">
      <p className="text-control font-semibold">
        <Bilingual label={L.customerAsks} stacked />
      </p>
      <p className="mt-1 text-xl font-semibold tabular-nums">{asked}</p>
      {request.note && <p className="mt-1 text-control wrap-break-word text-fg-2">“{request.note}”</p>}
      <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap">
        <Button disabled={busy !== null} onClick={() => show('AGREED')}>
          <Bilingual label={L.agree} />
        </Button>
        {roomBetween && (
          <Button variant="secondary" disabled={busy !== null} onClick={() => show('NEW_PRICE')}>
            <Bilingual label={L.newPrice} />
          </Button>
        )}
        <Button variant="ghost" busy={busy === 'KEPT'} disabled={busy !== null} onClick={() => answer({ answer: 'KEPT' })}>
          <Bilingual label={L.keepPrice} />
        </Button>
      </div>

      <ConfirmModal
        open={open === 'AGREED'}
        onClose={() => setOpen(null)}
        title={`${both(L.agreeTitle)} ${asked}`}
        body={both(L.priceOnlyDown)}
        confirmLabel={both(L.agree)}
        cancelLabel={both(L.notNow)}
        busy={busy === 'AGREED'}
        error={error}
        onConfirm={() => answer({ answer: 'AGREED' })}
      />
      <ConfirmModal
        open={open === 'NEW_PRICE'}
        onClose={() => setOpen(null)}
        title={both(L.newPrice)}
        body={`${both(L.yourBid)}: ${mine}. ${both(L.priceOnlyDown)}`}
        confirmLabel={both(L.sendPrice)}
        cancelLabel={both(L.notNow)}
        busy={busy === 'NEW_PRICE'}
        error={error}
        onConfirm={sendNewPrice}
      >
        <TextField
          label={<Bilingual label={L.yourPrice} />}
          required
          prefix="Rs"
          inputMode="numeric"
          value={amount}
          onChange={(e) => {
            setAmount(e.target.value.replace(/[^\d]/g, '').slice(0, 8))
            setFieldError(undefined)
          }}
          error={fieldError}
          className="tabular-nums"
          autoFocus
        />
      </ConfirmModal>
    </div>
  )
}
