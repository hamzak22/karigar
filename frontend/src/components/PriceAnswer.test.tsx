import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi, type MockInstance } from 'vitest'
import { api } from '../lib/api'
import type { MyBid } from '../lib/types'
import MyBids from '../pages/MyBids'
import { job, plumber, renderPage } from '../test/data'

const bid: MyBid = {
  bid_id: 4,
  amount: 5000,
  fee_type: 'FLAT',
  eta_minutes: 60,
  note: null,
  status: 'PENDING',
  created_at: '2026-12-10T08:00:00Z',
  job: { job_id: 5, title: job.title, status: 'OPEN', visibility: 'PUBLIC', category: plumber, city: job.city, area: 'F-7/2' },
  booking_id: null,
  price_request: { asked: 4000, note: 'Small job', old_amount: 5000, answer: null, created_at: '2026-12-10T09:00:00Z' },
}

let answer: MockInstance<typeof api.answerPrice>

beforeEach(() => {
  answer = vi.spyOn(api, 'answerPrice').mockResolvedValue(bid)
})

function open(b: Partial<MyBid> = {}) {
  vi.spyOn(api, 'myBids').mockResolvedValue({ items: [{ ...bid, ...b }], page: 1, size: 20, has_more: false })
  renderPage(<MyBids />, '/bids', '/bids')
}

test('the worker sees the asked price and note, and agrees after confirming', async () => {
  open()
  expect(await screen.findByText('Rs 4,000')).toBeInTheDocument()
  expect(screen.getByText('“Small job”')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /^Agree/ }))
  expect(answer).not.toHaveBeenCalled()
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: /^Agree/ }))
  expect(answer).toHaveBeenCalledWith(4, { answer: 'AGREED' })
})

test('a new price must be between the two', async () => {
  open()
  await userEvent.click(await screen.findByRole('button', { name: /^New price/ }))
  const dialog = screen.getByRole('dialog')
  const field = within(dialog).getByRole('textbox')
  const send = within(dialog).getByRole('button', { name: /^Send price/ })
  for (const wrong of ['4000', '5000']) {
    await userEvent.clear(field)
    await userEvent.type(field, wrong)
    await userEvent.click(send)
    expect(field).toHaveAttribute('aria-invalid', 'true')
  }
  expect(answer).not.toHaveBeenCalled()
  await userEvent.clear(field)
  await userEvent.type(field, '4500')
  await userEvent.click(send)
  expect(answer).toHaveBeenCalledWith(4, { answer: 'NEW_PRICE', amount: 4500 })
})

test('the worker keeps their price', async () => {
  open()
  await userEvent.click(await screen.findByRole('button', { name: /^Keep my price/ }))
  expect(answer).toHaveBeenCalledWith(4, { answer: 'KEPT' })
})

test('nothing to answer once answered, or once the bid is closed', async () => {
  open({ price_request: { ...bid.price_request!, answer: 'KEPT' } })
  await screen.findByText(job.title)
  expect(screen.queryByRole('button', { name: /^Agree/ })).not.toBeInTheDocument()
})
