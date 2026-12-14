import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest'
import { ago, eta, money, phone, plural, when } from './format'

test('the test machine is not on Pakistan time, so the time zone tests mean something', () => {
  expect(new Date('2026-12-10T12:00:00Z').getHours()).toBe(7)
})

describe('times', () => {
  test('are shown in Pakistan time, five hours ahead of UTC', () => {
    expect(when('2026-12-10T08:30:00Z')).toMatch(/^10 Dec.* 1:30\s?pm$/i)
  })

  test('roll over to the next day at midnight in Pakistan', () => {
    expect(when('2026-12-10T19:15:00Z')).toMatch(/^11 Dec.* 12:15\s?am$/i)
  })
})

describe('ago', () => {
  beforeEach(() => {
    vi.useFakeTimers({ now: new Date('2026-12-14T10:00:00Z') })
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  test.each([
    ['2026-12-14T09:59:30Z', 'just now'],
    ['2026-12-14T09:55:00Z', /^5 min/],
    ['2026-12-14T07:00:00Z', /^3 hr/],
    ['2026-12-13T10:00:00Z', 'yesterday'],
    ['2026-12-01T19:30:00Z', /^2 Dec$/], // already the 2nd in Pakistan
    ['2025-12-31T12:00:00Z', /^31 Dec 2025$/],
  ])('%s', (iso, shown) => {
    expect(ago(iso)).toMatch(shown)
  })

  test('the year follows Pakistan time too', () => {
    // 1 January 2026 in Pakistan, still 2025 in UTC.
    expect(ago('2025-12-31T20:00:00Z')).toMatch(/^1 Jan$/)
  })
})

test('money is whole rupees, with /hr for an hourly fee', () => {
  expect(money(2500)).toBe('Rs 2,500')
  expect(money(800, 'HOURLY')).toBe('Rs 800/hr')
  expect(money(800, 'FLAT')).toBe('Rs 800')
})

test.each([
  [30, '30 min'],
  [60, '1 hour'],
  [480, '8 hours'],
  [1440, '1 day'],
])('an arrival of %i minutes is %s', (minutes, shown) => {
  expect(eta(minutes)).toBe(shown)
})

test('phone numbers are shown the way they are written locally', () => {
  expect(phone('+923001234567')).toBe('0300 1234567')
})

test('plural', () => {
  expect([plural(1, 'bid'), plural(2, 'bid')]).toEqual(['1 bid', '2 bids'])
})
