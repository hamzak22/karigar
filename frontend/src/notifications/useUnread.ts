import { use } from 'react'
import { UnreadContext, type UnreadValue } from './context'

export function useUnread(): UnreadValue {
  const ctx = use(UnreadContext)
  if (!ctx) throw new Error('useUnread must be used inside <UnreadProvider>')
  return ctx
}
