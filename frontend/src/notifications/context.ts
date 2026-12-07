import { createContext } from 'react'

export interface UnreadValue {
  /** Unread notifications, or null before the first answer. */
  count: number | null
  /** Ask the server again now (after an action that may have changed it). */
  refresh: () => void
  /** Set it from an answer the app already has, such as after "Mark all read". */
  set: (count: number) => void
}

export const UnreadContext = createContext<UnreadValue | null>(null)
