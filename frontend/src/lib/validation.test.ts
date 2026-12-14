import { describe, expect, test } from 'vitest'
import { checkEmail, checkName, checkPassword, checkPhone, cleanPhone } from './validation'

// The same limits as backend/app/schemas/auth.py.

describe('REQ-AUTH-3 mobile numbers', () => {
  test.each(['03001234567', '+923001234567', '0300 1234567', '0300-1234567'])('accepts %s', (v) => {
    expect(checkPhone(v)).toBeUndefined()
  })
  test.each(['', '0300123456', '030012345678', '923001234567', '0512345678', 'abc'])('refuses "%s"', (v) => {
    expect(checkPhone(v)).toBeTruthy()
  })
  test('spaces and dashes are removed before sending', () => {
    expect(cleanPhone('0300-123 4567')).toBe('03001234567')
  })
})

describe('REQ-AUTH-4 passwords', () => {
  test.each(['karigar1', 'پاسورڈز1', `a1${'x'.repeat(126)}`])('accepts %s', (v) => {
    expect(checkPassword(v)).toBeUndefined()
  })
  test.each([
    ['short1', /at least 8/],
    ['onlyletters', /letter and one number/],
    ['12345678', /letter and one number/],
    [`a1${'x'.repeat(127)}`, /at most 128/],
  ])('refuses %s', (v, message) => {
    expect(checkPassword(v)).toMatch(message)
  })
})

test('REQ-AUTH-1 name and e-mail limits', () => {
  expect(checkName('Al')).toBeUndefined()
  expect(checkName(' A ')).toMatch(/at least 2/)
  expect(checkName('x'.repeat(101))).toMatch(/at most 100/)
  expect(checkEmail(' a@b.pk ')).toBeUndefined()
  expect(checkEmail('a@b')).toMatch(/valid e-mail/)
  expect(checkEmail(`${'x'.repeat(120)}@b.pk`)).toMatch(/valid e-mail/)
})
