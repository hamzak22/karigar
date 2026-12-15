// Sample records and a wrapper for tests that draw a page.

import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { AuthContext, type AuthValue } from '../auth/context'
import { ToastProvider } from '../components/Toast'
import type { Booking, Category, Job, Role, User } from '../lib/types'

export const plumber: Category = {
  category_id: 2,
  name_en: 'Plumber',
  name_roman_urdu: 'Nalkay wala',
  icon_key: 'droplets',
}
const city = { city_id: 1, name: 'Islamabad' }

const user: User = {
  user_id: 7,
  full_name: 'Adeel Aslam',
  email: 'adeel@example.com',
  phone: '+923001234567',
  registered_as: 'WORKER',
  is_worker: true,
  city,
  created_at: '2026-12-01T08:00:00Z',
}

/** An open public job as a matching worker sees it. */
export const job: Job = {
  job_id: 5,
  title: 'Kitchen tap leaking',
  description: 'The mixer tap drips all night long.',
  category: plumber,
  city,
  area: 'F-7/2',
  address_detail: null,
  budget: null,
  visibility: 'PUBLIC',
  status: 'OPEN',
  cancel_note: null,
  created_at: '2026-12-10T08:00:00Z',
  customer: { user_id: 3, full_name: 'Ayesha Khan' },
  target_worker: null,
  is_owner: false,
  bid_count: null,
  has_bid: false,
  my_bid_status: null,
  booking_id: null,
  is_saved: false,
}

export const booking: Booking = {
  booking_id: 9,
  status: 'SCHEDULED',
  agreed_price: 1500,
  fee_type: 'FLAT',
  created_at: '2026-12-10T08:00:00Z',
  started_at: null,
  done_at: null,
  confirm_by: null,
  not_done_reason: null,
  completed_at: null,
  cancelled_at: null,
  cancelled_by: null,
  cancel_reason: null,
  job: {
    job_id: 5,
    title: job.title,
    description: job.description,
    category: plumber,
    city,
    area: 'F-7/2',
    address_detail: 'House 12, Street 30',
  },
  customer: { user_id: 3, full_name: 'Ayesha Khan', phone: '+923017654321' },
  worker: { user_id: 7, full_name: 'Adeel Aslam', phone: '+923001234567' },
  my_role: 'WORKER',
  allowed_actions: ['IN_PROGRESS', 'CANCELLED'],
  review: null,
  can_review: false,
}

/** Draws `page` at `path` (a route pattern) for a signed-in account. */
export function renderPage(page: ReactNode, path: string, url: string, side: Role = 'WORKER') {
  const auth: AuthValue = {
    status: 'authenticated',
    user,
    side,
    setSide: () => {},
    login: async () => user,
    register: async () => user,
    enableWorker: async () => user,
    setUser: () => {},
    logout: () => {},
  }
  return render(
    <AuthContext value={auth}>
      <ToastProvider>
        <MemoryRouter initialEntries={[url]}>
          <Routes>
            <Route path={path} element={page} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </AuthContext>,
  )
}
