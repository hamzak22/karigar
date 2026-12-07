// Client-side checks that mirror backend/app/schemas/auth.py, so most mistakes are caught
// before a round trip. The server stays the authority: its field errors are shown too.

export type Errors<K extends string> = Partial<Record<K, string>>

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const PHONE = /^(03\d{9}|\+923\d{9})$/

/** Spaces and dashes are common when typing a number; the API accepts neither. */
export const cleanPhone = (v: string) => v.replace(/[\s-]/g, '')

export function checkName(v: string) {
  const n = v.trim()
  if (!n) return 'Enter your full name'
  if (n.length < 2) return 'Name must be at least 2 characters'
  if (n.length > 100) return 'Name must be at most 100 characters'
}

export function checkEmail(v: string) {
  const e = v.trim()
  if (!e) return 'Enter your e-mail address'
  if (e.length > 120 || !EMAIL.test(e)) return 'Enter a valid e-mail address, like name@example.com'
}

export function checkPhone(v: string) {
  if (!v.trim()) return 'Enter your mobile number'
  if (!PHONE.test(cleanPhone(v))) return 'Enter a Pakistani mobile number like 03001234567 or +923001234567'
}

export function checkPassword(v: string) {
  if (v.length < 8) return 'Password must be at least 8 characters'
  if (v.length > 128) return 'Password must be at most 128 characters'
  if (!/\p{L}/u.test(v) || !/\d/.test(v)) return 'Password must contain at least one letter and one number'
}
