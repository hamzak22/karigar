import { expect, test } from 'vitest'
import { both, L, type Label } from './labels'

const labels = Object.entries(L) as [string, Label][]

test('NFR-USE-1 every worker label has English and Roman Urdu', () => {
  const missing = labels.filter(([, { en, ur }]) => !en.trim() || !ur.trim()).map(([key]) => key)
  expect(missing).toEqual([])
})

test('Roman Urdu is written in Latin letters', () => {
  expect(labels.filter(([, { ur }]) => /[^\x20-\x7e]/.test(ur)).map(([key]) => key)).toEqual([])
})

test('phone tabs are short enough for a fifth of a 360 px screen', () => {
  const long = labels.filter(([key, { ur }]) => key.startsWith('tab') && ur.length > 12)
  expect(long).toEqual([])
})

test('both languages are joined on one line', () => {
  expect(both({ en: 'Send bid', ur: 'Bid bhejein' })).toBe('Send bid · Bid bhejein')
})
