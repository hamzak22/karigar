// Thin fetch wrapper for the Karigar API. Every error the backend sends has the shape
// {code, message, fields?} (REQ-COM-5); it is surfaced here as an ApiError.

import { trackRequest } from './slow'
import type {
  AuthOut,
  Bid,
  BidIn,
  BidSort,
  BidStatus,
  Booking,
  BookingStatus,
  Category,
  City,
  Job,
  JobIn,
  LoginIn,
  MyBid,
  Notification,
  Page,
  PriceAnswerIn,
  PriceRequestIn,
  ProfileUpdateIn,
  PublicWorkerProfile,
  RegisterIn,
  Review,
  ReviewIn,
  Role,
  SavedJob,
  SkillIn,
  StatusChangeIn,
  Ticket,
  TicketIn,
  User,
  WorkerProfile,
  WorkerSearchItem,
  WorkerSearchParams,
} from './types'

const BASE = `${(import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')}/api`
/** Long enough for a sleeping server to start (NFR-PERF-3). */
const TIMEOUT_MS = 60_000

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: Record<string, string>
  /** Seconds to wait, from Retry-After (login throttle, 429). */
  readonly retryAfter: number | null

  constructor(
    status: number,
    code: string,
    message: string,
    fields: Record<string, string> = {},
    retryAfter: number | null = null,
  ) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
    this.retryAfter = retryAfter
  }
}

let token: string | null = null
let onUnauthorized: (() => void) | null = null

export function setToken(value: string | null) {
  token = value
}

/** Called when a signed-in request gets 401 (expired token, deleted account). */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const settled = trackRequest()
  try {
    return await send<T>(method, path, body)
  } catch (err) {
    if (err instanceof DOMException && err.name === 'TimeoutError') {
      throw new ApiError(
        0,
        'TIMEOUT',
        method === 'GET'
          ? 'Karigar is taking too long to answer. Please try again.'
          : 'Karigar is taking too long to answer. Check whether it went through before you try again.',
      )
    }
    throw err
  } finally {
    settled()
  }
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let res: Response
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'TimeoutError') throw err
    throw new ApiError(0, 'NETWORK_ERROR', 'Could not reach Karigar. Check your connection and try again.')
  }

  if (res.ok) {
    return (res.status === 204 ? undefined : await res.json()) as T
  }

  const data = await res.json().catch(() => null)
  const retry = Number(res.headers.get('Retry-After'))
  const err = new ApiError(
    res.status,
    data?.code ?? 'HTTP_ERROR',
    data?.message ?? 'Something went wrong on our side. Please try again.',
    data?.fields ?? {},
    Number.isFinite(retry) && retry > 0 ? retry : null,
  )
  if (res.status === 401 && token && onUnauthorized) onUnauthorized()
  throw err
}

/** Turns any thrown value into a sentence fit to show. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message
  return 'Something went wrong. Please try again.'
}

/** Builds `?a=1&b=2`, leaving out empty values. */
function qs(params: Record<string, string | number | undefined | null>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')
  if (!entries.length) return ''
  return `?${new URLSearchParams(entries.map(([k, v]) => [k, String(v)]))}`
}

export const PAGE_SIZE = 20
/** Worker search shows pages of 10 (guide, Find Workers). */
export const SEARCH_PAGE_SIZE = 10

export const api = {
  // F1 auth
  register: (data: RegisterIn) => request<AuthOut>('POST', '/auth/register', data),
  login: (data: LoginIn) => request<AuthOut>('POST', '/auth/login', data),
  me: () => request<User>('GET', '/auth/me'),
  updateAccount: (data: { city_id: number }) => request<User>('PATCH', '/auth/me', data),
  enableWorkerMode: () => request<AuthOut>('POST', '/workers/me'),

  // F3 catalog
  cities: () => request<City[]>('GET', '/cities'),
  categories: () => request<Category[]>('GET', '/categories'),

  // F2 worker profiles
  myProfile: () => request<WorkerProfile>('GET', '/workers/me'),
  updateProfile: (data: ProfileUpdateIn) => request<WorkerProfile>('PUT', '/workers/me', data),
  replaceSkills: (skills: SkillIn[]) => request<WorkerProfile>('PUT', '/workers/me/skills', { skills }),
  worker: (id: number) => request<PublicWorkerProfile>('GET', `/workers/${id}`),

  // F4 jobs
  postJob: (data: JobIn) => request<Job>('POST', '/jobs', data),
  myJobs: (page: number) => request<Page<Job>>('GET', `/jobs/mine${qs({ page, size: PAGE_SIZE })}`),
  feed: (page: number, categoryId?: number) =>
    request<Page<Job>>('GET', `/jobs/feed${qs({ category_id: categoryId, page, size: PAGE_SIZE })}`),
  job: (id: number) => request<Job>('GET', `/jobs/${id}`),
  cancelJob: (id: number) => request<Job>('POST', `/jobs/${id}/cancel`),
  declineJob: (id: number, note?: string) =>
    request<Job>('POST', `/jobs/${id}/decline`, note ? { note } : undefined),

  // F5 bids, F6 accept
  submitBid: (jobId: number, data: BidIn) => request<Bid>('POST', `/jobs/${jobId}/bids`, data),
  jobBids: (jobId: number, sort: BidSort, page: number) =>
    request<Page<Bid>>('GET', `/jobs/${jobId}/bids${qs({ sort, page, size: PAGE_SIZE })}`),
  myBids: (page: number, status?: BidStatus) =>
    request<Page<MyBid>>('GET', `/bids/mine${qs({ status, page, size: PAGE_SIZE })}`),
  acceptBid: (bidId: number) => request<Booking>('POST', `/bids/${bidId}/accept`),
  declineBid: (bidId: number) => request<Bid>('POST', `/bids/${bidId}/decline`),
  askLowerPrice: (bidId: number, data: PriceRequestIn) => request<Bid>('POST', `/bids/${bidId}/price-requests`, data),
  answerPrice: (bidId: number, data: PriceAnswerIn) => request<MyBid>('POST', `/bids/${bidId}/price-answer`, data),

  // F7 lifecycle, F8 reviews
  bookings: (page: number, side?: Role, status?: BookingStatus) =>
    request<Page<Booking>>('GET', `/bookings${qs({ side, status, page, size: PAGE_SIZE })}`),
  booking: (id: number) => request<Booking>('GET', `/bookings/${id}`),
  changeBookingStatus: (id: number, data: StatusChangeIn) =>
    request<Booking>('PATCH', `/bookings/${id}/status`, data),
  review: (id: number, data: ReviewIn) => request<Review>('POST', `/bookings/${id}/review`, data),

  // F9 search
  searchWorkers: (params: WorkerSearchParams, page: number) =>
    request<Page<WorkerSearchItem>>(
      'GET',
      `/workers${qs({
        category_id: params.category_id,
        city_id: params.city_id,
        min_rating: params.min_rating,
        available_only: params.available_only ? 'true' : undefined,
        sort: params.sort,
        page,
        size: SEARCH_PAGE_SIZE,
      })}`,
    ),

  // F10 notifications
  notifications: (page: number, unreadOnly = false) =>
    request<Page<Notification>>(
      'GET',
      `/notifications${qs({ unread_only: unreadOnly ? 'true' : undefined, page, size: PAGE_SIZE })}`,
    ),
  unreadCount: () => request<{ unread: number }>('GET', '/notifications/unread-count'),
  markRead: (id: number) => request<Notification>('POST', `/notifications/${id}/read`),
  markAllRead: () => request<{ updated: number }>('POST', '/notifications/read-all'),

  // F11 saved jobs
  savedJobs: (page: number) => request<Page<SavedJob>>('GET', `/saved-jobs${qs({ page, size: PAGE_SIZE })}`),
  saveJob: (jobId: number) => request<void>('PUT', `/saved-jobs/${jobId}`),
  unsaveJob: (jobId: number) => request<void>('DELETE', `/saved-jobs/${jobId}`),

  // Help & support
  createTicket: (data: TicketIn) => request<Ticket>('POST', '/support/tickets', data),
  tickets: (page: number) => request<Page<Ticket>>('GET', `/support/tickets${qs({ page, size: PAGE_SIZE })}`),
  ticket: (id: number) => request<Ticket>('GET', `/support/tickets/${id}`),
}
