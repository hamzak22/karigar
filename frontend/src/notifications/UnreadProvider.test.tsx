import { act, render } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { api } from '../lib/api'
import { UnreadProvider } from './UnreadProvider'

let hidden = false

beforeEach(() => {
  hidden = false
  vi.useFakeTimers()
  vi.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden)
})
afterEach(() => {
  vi.useRealTimers()
})

const wait = (seconds: number) => act(() => vi.advanceTimersByTimeAsync(seconds * 1000))

test('REQ-COM-8 the unread count is polled every 30 seconds, and not while the tab is hidden', async () => {
  const poll = vi.spyOn(api, 'unreadCount').mockResolvedValue({ unread: 2 })
  render(
    <MemoryRouter>
      <UnreadProvider>{null}</UnreadProvider>
    </MemoryRouter>,
  )
  await wait(0)
  expect(poll).toHaveBeenCalledTimes(1)
  await wait(60)
  expect(poll).toHaveBeenCalledTimes(3)

  hidden = true
  await wait(120)
  expect(poll).toHaveBeenCalledTimes(3)

  hidden = false
  document.dispatchEvent(new Event('visibilitychange'))
  await wait(0)
  expect(poll).toHaveBeenCalledTimes(4)
})
