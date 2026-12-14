import { screen } from '@testing-library/react'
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
