import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test, vi } from 'vitest'
import { api } from '../lib/api'
import type { Booking } from '../lib/types'
import { booking, renderPage } from '../test/data'
import BookingDetail from './BookingDetail'

function open(b: Partial<Booking> = {}) {
  vi.spyOn(api, 'booking').mockResolvedValue({ ...booking, ...b })
  return renderPage(<BookingDetail />, '/bookings/:id', '/bookings/9')
}

test('NFR-USE-1 a worker sees the booking in both languages', async () => {
  open()
  expect(await screen.findByRole('button', { name: 'Start job · Kaam shuru' })).toBeInTheDocument()
  expect(screen.getByText('Scheduled · Tay ho gaya')).toBeInTheDocument()
})

test('the customer sees the same booking in English only', async () => {
  const { container } = open({ my_role: 'CUSTOMER', allowed_actions: ['CANCELLED'] })
  expect(await screen.findByRole('button', { name: 'Cancel booking' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Start job/ })).not.toBeInTheDocument()
  expect(container.textContent).not.toMatch(/Tay ho gaya|Jagah/)
})

test('REQ-LIFE-7 REQ-UI-7 cancelling asks first, and needs a reason', async () => {
  const change = vi.spyOn(api, 'changeBookingStatus').mockResolvedValue({ ...booking, status: 'CANCELLED' })
  open()
  await userEvent.click(await screen.findByRole('button', { name: /Cancel booking/ }))
  const dialog = screen.getByRole('dialog')
  const confirm = within(dialog).getByRole('button', { name: /Cancel booking/ })
  await userEvent.click(confirm)
  expect(within(dialog).getByText(/Say why you are cancelling/)).toBeInTheDocument()
  expect(change).not.toHaveBeenCalled()

  await userEvent.type(within(dialog).getByRole('textbox'), 'Customer moved')
  await userEvent.click(confirm)
  expect(change).toHaveBeenCalledWith(9, { status: 'CANCELLED', reason: 'Customer moved' })
})

test('TBD-6 a deleted account shows no phone number and no profile link', async () => {
  open({
    my_role: 'CUSTOMER',
    status: 'COMPLETED',
    allowed_actions: [],
    can_review: true,
    worker: { user_id: 7, full_name: 'Deleted user', phone: null },
  })
  expect(await screen.findByText('Deleted user')).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Deleted user' })).not.toBeInTheDocument()
  expect(screen.queryByText(/null|Call/)).not.toBeInTheDocument()
  expect(screen.getByText('How was the worker?')).toBeInTheDocument()
})

const waiting: Partial<Booking> = {
  status: 'AWAITING_CONFIRMATION',
  started_at: '2026-12-10T09:00:00Z',
  done_at: '2026-12-10T10:00:00Z',
  confirm_by: '2026-12-12T10:00:00Z',
}

test('BR-8 the worker cannot complete a booking, only wait for the customer', async () => {
  open({ ...waiting, allowed_actions: [] })
  expect(await screen.findByText(/Waiting for the customer to confirm/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Confirm|Not finished|Start job|Cancel/ })).not.toBeInTheDocument()
})

test('BR-8 the customer confirms the work', async () => {
  const change = vi
    .spyOn(api, 'changeBookingStatus')
    .mockResolvedValue({ ...booking, my_role: 'CUSTOMER', status: 'COMPLETED', allowed_actions: [], can_review: true })
  open({ ...waiting, my_role: 'CUSTOMER', allowed_actions: ['COMPLETED', 'IN_PROGRESS'] })
  await userEvent.click(await screen.findByRole('button', { name: 'Confirm completion' }))
  await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirm completion' }))
  expect(change).toHaveBeenCalledWith(9, { status: 'COMPLETED' })
  expect(await screen.findByRole('button', { name: 'Submit review' })).toBeInTheDocument()
})

test('BR-8 the customer sends unfinished work back, with a reason', async () => {
  const change = vi.spyOn(api, 'changeBookingStatus').mockResolvedValue({ ...booking, status: 'IN_PROGRESS' })
  open({ ...waiting, my_role: 'CUSTOMER', allowed_actions: ['COMPLETED', 'IN_PROGRESS'] })
  await userEvent.click(await screen.findByRole('button', { name: 'Not finished' }))
  const dialog = screen.getByRole('dialog')
  const send = within(dialog).getByRole('button', { name: 'Send back' })
  await userEvent.click(send)
  expect(within(dialog).getByText(/Say what is not finished/)).toBeInTheDocument()
  expect(change).not.toHaveBeenCalled()
  await userEvent.type(within(dialog).getByRole('textbox'), 'Still leaks')
  await userEvent.click(send)
  expect(change).toHaveBeenCalledWith(9, { status: 'IN_PROGRESS', reason: 'Still leaks' })
})
