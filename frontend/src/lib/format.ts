import { L, type Label } from '../i18n/labels'
import type { Availability, BidStatus, BookingStatus, FeeType, JobStatus, SupportTopic, TicketStatus } from './types'

const number = new Intl.NumberFormat('en-PK')

/** Whole rupees: "Rs 1,500", or "Rs 800/hr" for an hourly fee. */
export function money(amount: number, fee?: FeeType) {
  return `Rs ${number.format(amount)}${fee === 'HOURLY' ? '/hr' : ''}`
}

/** The arrival times a bid may promise (TBD-4), in minutes. */
export const ETA_OPTIONS = [30, 60, 120, 240, 480, 1440] as const

export function eta(minutes: number) {
  if (minutes < 60) return `${minutes} min`
  if (minutes === 1440) return '1 day'
  const h = minutes / 60
  return `${h} ${h === 1 ? 'hour' : 'hours'}`
}

// Dates are shown in Pakistan time, wherever the device thinks it is.
const timeZone = 'Asia/Karachi'
const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto', style: 'short' })
const dateFmt = new Intl.DateTimeFormat('en-PK', { day: 'numeric', month: 'short', timeZone })
const dateYearFmt = new Intl.DateTimeFormat('en-PK', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone,
})
const yearFmt = new Intl.DateTimeFormat('en', { year: 'numeric', timeZone })
const dateTimeFmt = new Intl.DateTimeFormat('en-PK', {
  day: 'numeric',
  month: 'short',
  hour: 'numeric',
  minute: '2-digit',
  timeZone,
})

/** "5 min ago", "3 hr ago", then a date once it is over a week old. */
export function ago(iso: string) {
  const then = new Date(iso)
  const s = Math.round((then.getTime() - Date.now()) / 1000)
  const abs = Math.abs(s)
  if (abs < 60) return 'just now'
  if (abs < 3600) return relative.format(Math.round(s / 60), 'minute')
  if (abs < 86400) return relative.format(Math.round(s / 3600), 'hour')
  if (abs < 7 * 86400) return relative.format(Math.round(s / 86400), 'day')
  return yearFmt.format(then) === yearFmt.format(new Date()) ? dateFmt.format(then) : dateYearFmt.format(then)
}

export const when = (iso: string) => dateTimeFmt.format(new Date(iso))

/** Badge tone: `active` work in hand, `done`, `off` for ended without work, `wait`. */
export type Tone = 'wait' | 'active' | 'done' | 'off'

export const JOB_STATUS: Record<JobStatus, [string, Tone]> = {
  OPEN: ['Open', 'wait'],
  IN_PROGRESS: ['Booked', 'active'],
  COMPLETED: ['Completed', 'done'],
  CANCELLED: ['Cancelled', 'off'],
}

export const BID_STATUS: Record<BidStatus, [string, Tone]> = {
  PENDING: ['Pending', 'wait'],
  ACCEPTED: ['Accepted', 'done'],
  REJECTED: ['Not chosen', 'off'],
}

export const BOOKING_STATUS: Record<BookingStatus, [string, Tone]> = {
  SCHEDULED: ['Scheduled', 'wait'],
  IN_PROGRESS: ['In progress', 'active'],
  AWAITING_CONFIRMATION: ['To confirm', 'wait'],
  COMPLETED: ['Completed', 'done'],
  CANCELLED: ['Cancelled', 'off'],
}

// The same words with their Roman Urdu, for the worker screens.
export const BID_LABEL: Record<BidStatus, Label> = {
  PENDING: L.pending,
  ACCEPTED: L.accepted,
  REJECTED: L.notChosen,
}

export const BOOKING_LABEL: Record<BookingStatus, Label> = {
  SCHEDULED: L.scheduled,
  IN_PROGRESS: L.inProgress,
  AWAITING_CONFIRMATION: L.toConfirm,
  COMPLETED: L.completed,
  CANCELLED: L.cancelled,
}

export const AVAILABILITY_LABEL: Record<Availability, Label> = {
  AVAILABLE: L.available,
  BUSY: L.busy,
  OFFLINE: L.offlineShort,
}

export const TICKET_STATUS: Record<TicketStatus, [string, Tone]> = {
  OPEN: ['Received', 'wait'],
  IN_PROGRESS: ['In progress', 'active'],
  RESOLVED: ['Resolved', 'done'],
}

export const SUPPORT_TOPICS: Record<SupportTopic, string> = {
  BOOKING: 'A booking',
  JOB: 'A job or bid',
  PAYMENT: 'Price or payment',
  SAFETY: 'Safety or behaviour',
  ACCOUNT: 'My account',
  APP_PROBLEM: 'Something isn’t working',
  OTHER: 'Something else',
}

export const AVAILABILITY: Record<Availability, string> = {
  AVAILABLE: 'Available',
  BUSY: 'Busy',
  OFFLINE: 'Offline',
}

/** "+923001234567" → "0300 1234567", the way numbers are written locally. */
export function phone(p: string) {
  const local = p.startsWith('+92') ? `0${p.slice(3)}` : p
  return local.length === 11 ? `${local.slice(0, 4)} ${local.slice(4)}` : local
}

export function plural(n: number, one: string, many = `${one}s`) {
  return `${n} ${n === 1 ? one : many}`
}
