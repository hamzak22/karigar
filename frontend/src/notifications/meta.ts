// What each notification type opens, and which side of the marketplace it belongs to.
// Types come from backend/app/services/notification_templates.py.

import {
  CalendarX,
  CircleCheck,
  CircleX,
  LifeBuoy,
  MessageCircleReply,
  HandCoins,
  PlayCircle,
  Send,
  Star,
  ThumbsUp,
  Undo2,
  type LucideIcon,
} from 'lucide-react'
import type { Notification, Role } from '../lib/types'

/** The side whose screens the notification is about; null when it can be either. */
const SIDE: Record<string, Role> = {
  NEW_BID: 'CUSTOMER',
  DIRECT_DECLINED: 'CUSTOMER',
  BID_WITHDRAWN: 'CUSTOMER',
  PRICE_ANSWER: 'CUSTOMER',
  BOOKING_STARTED: 'CUSTOMER',
  BOOKING_DONE: 'CUSTOMER',
  BOOKING_COMPLETED: 'CUSTOMER',
  BOOKING_NOT_DONE: 'WORKER',
  BOOKING_CONFIRMED: 'WORKER',
  DIRECT_REQUEST: 'WORKER',
  JOB_CANCELLED: 'WORKER',
  BID_ACCEPTED: 'WORKER',
  BID_NOT_CHOSEN: 'WORKER',
  BID_DECLINED: 'WORKER',
  PRICE_REQUEST: 'WORKER',
  REVIEW_POSTED: 'WORKER',
}

export const sideFor = (n: Notification): Role | null => SIDE[n.type] ?? null

export const NOTIFICATION_ICONS: Record<string, LucideIcon> = {
  NEW_BID: HandCoins,
  DIRECT_REQUEST: Send,
  DIRECT_DECLINED: CircleX,
  JOB_CANCELLED: CircleX,
  BID_WITHDRAWN: CircleX,
  BID_NOT_CHOSEN: CircleX,
  BID_DECLINED: CircleX,
  PRICE_REQUEST: HandCoins,
  PRICE_ANSWER: HandCoins,
  BID_ACCEPTED: CircleCheck,
  BOOKING_STARTED: PlayCircle,
  BOOKING_DONE: ThumbsUp,
  BOOKING_COMPLETED: CircleCheck,
  BOOKING_CONFIRMED: CircleCheck,
  BOOKING_NOT_DONE: Undo2,
  BOOKING_REOPENED: Undo2,
  BOOKING_CANCELLED: CalendarX,
  REVIEW_POSTED: Star,
  SUPPORT_REPLY: MessageCircleReply,
  SUPPORT_IN_PROGRESS: LifeBuoy,
  SUPPORT_RESOLVED: CircleCheck,
}


/** Where tapping it goes. A review is shown on the worker's own public profile. */
export function linkFor(n: Notification, myId: number): string | null {
  if (n.ref_id === null) return null
  switch (n.ref_type) {
    case 'JOB':
      return `/jobs/${n.ref_id}`
    case 'BOOKING':
      return `/bookings/${n.ref_id}`
    case 'BID':
      return '/bids'
    case 'REVIEW':
      return `/workers/${myId}`
    case 'TICKET':
      return `/help/requests/${n.ref_id}`
    default:
      return null
  }
}
