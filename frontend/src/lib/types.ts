// Mirrors backend/app/schemas: auth, catalog, workers, jobs, bids, bookings, notifications,
// common and support.

export type Role = 'CUSTOMER' | 'WORKER'

export interface City {
  city_id: number
  name: string
}

export interface Category {
  category_id: number
  name_en: string
  name_roman_urdu: string
  icon_key: string
}

export interface Page<T> {
  items: T[]
  page: number
  size: number
  has_more: boolean
}

// ---- F1 auth ----

export interface User {
  user_id: number
  full_name: string
  email: string
  phone: string
  registered_as: Role
  is_worker: boolean
  city: City
  created_at: string
}

export interface AuthOut {
  access_token: string
  token_type: 'bearer'
  expires_at: string
  user: User
}

export interface RegisterIn {
  full_name: string
  email: string
  phone: string
  password: string
  city_id: number
  role: Role
}

export interface LoginIn {
  email: string
  password: string
}

// ---- F2 worker profiles ----

export type Availability = 'AVAILABLE' | 'BUSY' | 'OFFLINE'

export interface Skill {
  category: Category
  hourly_rate: number
}

export interface WorkerProfile {
  worker_id: number
  full_name: string
  city: City
  bio: string
  experience_years: number
  availability: Availability
  avg_rating: number
  rating_count: number
  skills: Skill[]
}

export interface WorkerReview {
  rating: number
  comment: string | null
  customer_name: string
  created_at: string
}

export interface PublicWorkerProfile extends WorkerProfile {
  recent_reviews: WorkerReview[]
}

export interface ProfileUpdateIn {
  bio?: string
  experience_years?: number
  availability?: Availability
}

export interface SkillIn {
  category_id: number
  hourly_rate: number
}

// ---- F9 search ----

export type WorkerSort = 'rating' | 'rate'

export interface WorkerSearchItem {
  worker_id: number
  full_name: string
  city: City
  bio: string
  experience_years: number
  availability: Availability
  avg_rating: number
  rating_count: number
  /** The rate for the trade searched for, or the lowest rate without a trade filter. */
  hourly_rate: number
  skills: Skill[]
}

export interface WorkerSearchParams {
  category_id?: number
  city_id?: number
  min_rating?: number
  available_only?: boolean
  sort: WorkerSort
}

// ---- F4 jobs ----

export type Visibility = 'PUBLIC' | 'DIRECT'
export type JobStatus = 'OPEN' | 'IN_PROGRESS' | 'COMPLETED' | 'CANCELLED'

export interface Person {
  user_id: number
  full_name: string
}

export interface Job {
  job_id: number
  title: string
  description: string
  category: Category
  city: City
  area: string
  address_detail: string | null
  budget: number | null
  visibility: Visibility
  status: JobStatus
  cancel_note: string | null
  created_at: string
  customer: Person
  target_worker: Person | null
  is_owner: boolean
  bid_count: number | null
  has_bid: boolean
  my_bid_status: BidStatus | null
  booking_id: number | null
  /** Whether the viewing worker has saved it (F11). */
  is_saved: boolean
}

export interface SavedJob {
  saved_at: string
  /** False once the job is no longer open to this worker. */
  available: boolean
  job: Job
}

export interface JobIn {
  category_id: number
  title: string
  description: string
  city_id: number
  area: string
  address_detail?: string
  budget?: number
  visibility: Visibility
  target_worker_id?: number
}

// ---- F5 bids ----

export type FeeType = 'FLAT' | 'HOURLY'
export type BidStatus = 'PENDING' | 'ACCEPTED' | 'REJECTED'
export type BidSort = 'price' | 'eta' | 'rating'

/** The latest time the customer asked for a lower price on a bid. */
export interface PriceRequest {
  asked: number
  note: string | null
  old_amount: number // the bid's price when the customer asked
  answer: 'AGREED' | 'NEW_PRICE' | 'KEPT' | null // null while the worker has not answered
  created_at: string
}

export interface PriceRequestIn {
  amount: number
  note?: string
}

export interface PriceAnswerIn {
  answer: 'AGREED' | 'NEW_PRICE' | 'KEPT'
  amount?: number
}

export interface Bidder {
  worker_id: number
  full_name: string
  avg_rating: number
  rating_count: number
  experience_years: number
  availability: Availability
}

export interface Bid {
  bid_id: number
  job_id: number
  amount: number
  fee_type: FeeType
  eta_minutes: number
  note: string | null
  status: BidStatus
  created_at: string
  worker: Bidder
  price_request: PriceRequest | null
  price_requests_left: number
}

export interface BidIn {
  amount: number
  fee_type: FeeType
  eta_minutes: number
  note?: string
}

export interface MyBid {
  bid_id: number
  amount: number
  fee_type: FeeType
  eta_minutes: number
  note: string | null
  status: BidStatus
  created_at: string
  job: {
    job_id: number
    title: string
    status: JobStatus
    visibility: Visibility
    category: Category
    city: City
    area: string
  }
  booking_id: number | null
  price_request: PriceRequest | null
}

// ---- F6 to F8 bookings and reviews ----

export type BookingStatus = 'SCHEDULED' | 'IN_PROGRESS' | 'AWAITING_CONFIRMATION' | 'COMPLETED' | 'CANCELLED'

export interface Party {
  user_id: number
  full_name: string
  phone: string | null // null once the account has been deleted
}

export interface Booking {
  booking_id: number
  status: BookingStatus
  agreed_price: number
  fee_type: FeeType
  created_at: string
  started_at: string | null
  done_at: string | null // when the worker last marked it done
  confirm_by: string | null // set while it waits for the customer; then it completes by itself
  not_done_reason: string | null // why the customer last sent it back
  completed_at: string | null
  cancelled_at: string | null
  cancelled_by: Role | null
  cancel_reason: string | null
  job: {
    job_id: number
    title: string
    description: string
    category: Category
    city: City
    area: string
    address_detail: string | null
  }
  customer: Party
  worker: Party
  my_role: Role
  allowed_actions: BookingStatus[]
  review: { review_id: number; rating: number; comment: string | null; created_at: string } | null
  can_review: boolean
}

export interface StatusChangeIn {
  status: BookingStatus
  reason?: string
}

export interface ReviewIn {
  rating: number
  comment?: string
}

export interface Review {
  review_id: number
  booking_id: number
  worker_id: number
  rating: number
  comment: string | null
  created_at: string
}

// ---- F10 notifications ----

export type RefType = 'JOB' | 'BID' | 'BOOKING' | 'REVIEW' | 'TICKET'

export interface Notification {
  notification_id: number
  type: string
  message: string
  ref_type: RefType | null
  ref_id: number | null
  is_read: boolean
  created_at: string
}

// ---- Help & support ----

export type SupportTopic = 'ACCOUNT' | 'JOB' | 'BOOKING' | 'PAYMENT' | 'SAFETY' | 'APP_PROBLEM' | 'OTHER'
export type TicketStatus = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED'

export interface Ticket {
  ticket_id: number
  topic: SupportTopic
  subject: string
  message: string
  booking_id: number | null
  status: TicketStatus
  /** The team's answer, once there is one. */
  reply: string | null
  created_at: string
  updated_at: string
}

export interface TicketIn {
  topic: SupportTopic
  subject: string
  message: string
  booking_id?: number
}
