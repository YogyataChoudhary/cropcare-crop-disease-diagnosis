// Auth state shared by the guard, the shell and Login (FR-W01, FR-W80). Components live in components/Auth.tsx.
import { createContext, useContext } from 'react'
import type { User } from '@shared/types'

export interface AuthState {
  token: string | null
  user: User | null                 // null while /me is loading after a reload
  /** Why the user is on Login (session ended), or a /me failure other than 401 (server unreachable). */
  notice: string | null
  meError: unknown
  retryMe: () => void
  /** Signs in; throws Error('This account cannot use the portal') for non-officers (the session is closed). */
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth outside AuthProvider')
  return ctx
}

export const NOT_OFFICER = 'This account cannot use the portal'
