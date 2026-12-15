import { screen } from '@testing-library/react'
import { expect, test, vi } from 'vitest'
import { api } from '../lib/api'
import { booking, renderPage } from '../test/data'
import SupportNew from './SupportNew'

test('Report a problem opens the form with its booking chosen, even an older one', async () => {
  vi.spyOn(api, 'bookings').mockResolvedValue({ items: [], page: 1, size: 20, has_more: false })
  vi.spyOn(api, 'booking').mockResolvedValue(booking)
  renderPage(<SupportNew />, '/help/new', '/help/new?booking=9')
  expect(await screen.findByRole('combobox', { name: /Which booking/ })).toHaveValue('9')
  expect(screen.getByRole('combobox', { name: /What is it about/ })).toHaveValue('BOOKING')
})

test('a booking that cannot be opened is left out', async () => {
  vi.spyOn(api, 'bookings').mockResolvedValue({ items: [booking], page: 1, size: 20, has_more: false })
  vi.spyOn(api, 'booking').mockRejectedValue(new Error('not found'))
  renderPage(<SupportNew />, '/help/new', '/help/new?booking=55')
  expect(await screen.findByRole('combobox', { name: /Which booking/ })).toHaveValue('')
})
