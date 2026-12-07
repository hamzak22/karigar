import { createContext } from 'react'
import type { LoginIn, RegisterIn, Role, User } from '../lib/types'

export type AuthStatus = 'loading' | 'authenticated' | 'guest'

export interface AuthValue {
  status: AuthStatus
  user: User | null
  /**
   * The side of the marketplace on screen: hiring (CUSTOMER) or working (WORKER). Frontend
   * only; the server never tracks it. Always CUSTOMER while worker mode is off.
   */
  side: Role
  setSide: (side: Role) => void
  login: (data: LoginIn) => Promise<User>
  register: (data: RegisterIn) => Promise<User>
  /** Turns on worker mode; the server sends a fresh token carrying the worker claim. */
  enableWorker: () => Promise<User>
  /** Store a user the server sent back after an account change. */
  setUser: (user: User) => void
  logout: () => void
}

export const AuthContext = createContext<AuthValue | null>(null)
