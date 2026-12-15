import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi, type MockInstance } from 'vitest'
import { api, ApiError } from '../lib/api'
import type { Bid, Job } from '../lib/types'
import { job, renderPage } from '../test/data'
import JobDetail from './JobDetail'

let submit: MockInstance<typeof api.submitBid>

beforeEach(() => {
  vi.spyOn(api, 'job').mockResolvedValue(job)
  submit = vi.spyOn(api, 'submitBid').mockRejectedValue(new Error('not expected'))
})

const open = (as: 'worker' | 'owner' = 'worker') =>
  renderPage(<JobDetail />, '/jobs/:id', '/jobs/5', as === 'worker' ? 'WORKER' : 'CUSTOMER')
const price = () => screen.findByRole('textbox', { name: /Your price/ })
const send = () => screen.getByRole('button', { name: /Send bid/ })

test('NFR-USE-1 the bid form is labelled in both languages', async () => {
  open()
  expect(await price()).toHaveAccessibleName(/Your price · Aap ka rate/)
  expect(send()).toHaveAccessibleName('Send bid · Bid bhejein')
})

test('REQ-UI-6 the bid form asks for price, fee, arrival and a note, nothing else', async () => {
  open()
  await price()
  expect(screen.getAllByRole('textbox')).toHaveLength(2) // price and note
  expect(screen.getAllByRole('radio')).toHaveLength(2) // whole job, per hour
  expect(screen.getAllByRole('button', { pressed: false }).filter((b) => /min|hour|day/.test(b.textContent))).toHaveLength(6)
})

test('REQ-BID-1 an empty bid is stopped with a message at each field', async () => {
  open()
  await price()
  await userEvent.click(send())
  expect(await price()).toHaveAttribute('aria-invalid', 'true')
  expect(screen.getByText('Enter your price · Apna rate likhein')).toBeInTheDocument()
  expect(screen.getByText(/Choose when you can come/)).toBeInTheDocument()
  expect(submit).not.toHaveBeenCalled()
})

async function fill() {
  await userEvent.type(await price(), '1,500')
  await userEvent.click(screen.getByRole('radio', { name: /Per hour/ }))
  await userEvent.click(screen.getByRole('button', { name: '1 hour' }))
}

test('REQ-BID-1 a bid is sent as whole rupees, with no empty note', async () => {
  submit.mockResolvedValue({} as Bid)
  open()
  await fill()
  await userEvent.click(send())
  expect(submit).toHaveBeenCalledWith(5, { amount: 1500, fee_type: 'HOURLY', eta_minutes: 60 })
  expect(await screen.findByText(/You’ll hear back/)).toBeInTheDocument()
})

test('REQ-UI-5 a field error from the server lands on its field and the rest stays', async () => {
  submit.mockRejectedValue(new ApiError(422, 'VALIDATION_ERROR', 'Check the form', { amount: 'Too high' }))
  open()
  await fill()
  await userEvent.click(send())
  expect(await screen.findByText('Too high')).toBeInTheDocument()
  expect(await price()).toHaveValue('1500')
  expect(screen.getByRole('button', { name: '1 hour' })).toHaveAttribute('aria-pressed', 'true')
})

test('the owner sees the same page in English only', async () => {
  const own: Job = { ...job, is_owner: true, bid_count: 0 }
  vi.spyOn(api, 'job').mockResolvedValue(own)
  vi.spyOn(api, 'jobBids').mockResolvedValue({ items: [], page: 1, size: 20, has_more: false })
  const { container } = open('owner')
  expect(await screen.findByText('Location')).toBeInTheDocument()
  expect(container.textContent).not.toMatch(/Jagah|Bid bhejein/)
})

// ---- The customer answers a bid ----

const bid: Bid = {
  bid_id: 4,
  job_id: 5,
  amount: 5000,
  fee_type: 'FLAT',
  eta_minutes: 60,
  note: null,
  status: 'PENDING',
  created_at: '2026-12-10T08:00:00Z',
  worker: { worker_id: 7, full_name: 'Adeel Aslam', avg_rating: 4.5, rating_count: 2, experience_years: 3, availability: 'AVAILABLE' },
  price_request: null,
  price_requests_left: 3,
}

function openBids(b: Partial<Bid> = {}) {
  vi.spyOn(api, 'job').mockResolvedValue({ ...job, is_owner: true, bid_count: 1 })
  vi.spyOn(api, 'jobBids').mockResolvedValue({ items: [{ ...bid, ...b }], page: 1, size: 20, has_more: false })
  open('owner')
}

test('the customer asks for a lower price, which must be below the bid', async () => {
  const ask = vi.spyOn(api, 'askLowerPrice').mockResolvedValue(bid)
  openBids()
  await userEvent.click(await screen.findByRole('button', { name: 'Ask for a lower price' }))
  const dialog = screen.getByRole('dialog')
  const field = within(dialog).getByRole('textbox', { name: /Your price/ })
  const sendIt = within(dialog).getByRole('button', { name: 'Send' })
  await userEvent.type(field, '5000')
  await userEvent.click(sendIt)
  expect(within(dialog).getByText('Enter less than Rs 5,000')).toBeInTheDocument()
  expect(ask).not.toHaveBeenCalled()
  await userEvent.clear(field)
  await userEvent.type(field, '4000')
  await userEvent.click(sendIt)
  expect(ask).toHaveBeenCalledWith(4, { amount: 4000 })
})

test('while the worker decides, the bid can be accepted but not haggled over', async () => {
  openBids({
    price_requests_left: 2,
    price_request: { asked: 4000, note: null, old_amount: 5000, answer: null, created_at: '2026-12-10T09:00:00Z' },
  })
  expect(await screen.findByText(/You asked for Rs 4,000. Waiting/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Accept bid' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Ask for a lower price' })).not.toBeInTheDocument()
})

test('after three requests the customer can only accept or decline', async () => {
  openBids({
    price_requests_left: 0,
    price_request: { asked: 4000, note: null, old_amount: 5000, answer: 'KEPT', created_at: '2026-12-10T09:00:00Z' },
  })
  expect(await screen.findByText(/They kept their price/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Ask for a lower price' })).not.toBeInTheDocument()
})

test('declining a bid asks first', async () => {
  const decline = vi.spyOn(api, 'declineBid').mockResolvedValue({ ...bid, status: 'REJECTED' })
  openBids()
  await userEvent.click(await screen.findByRole('button', { name: 'Decline' }))
  expect(decline).not.toHaveBeenCalled()
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Decline bid' }))
  expect(decline).toHaveBeenCalledWith(4)
})

test('a worker whose bid was declined is not told to wait', async () => {
  vi.spyOn(api, 'job').mockResolvedValue({ ...job, has_bid: true, my_bid_status: 'REJECTED' })
  open()
  expect(await screen.findByText(/Not chosen/)).toBeInTheDocument()
  expect(screen.queryByText(/You’ll hear back/)).not.toBeInTheDocument()
})
