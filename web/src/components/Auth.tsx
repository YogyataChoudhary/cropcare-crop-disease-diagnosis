import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import type { User } from '@shared/types'
import { api, ApiFailure, getToken, onUnauthorised, setToken } from '../api'
import { AuthContext, NOT_OFFICER, useAuth } from '../lib/auth'
import type { AuthState } from '../lib/auth'
import { ErrorNotice, Loading } from './EmptyState'

/** Token in localStorage, user from /auth/login or /me; any 401 ends the session (FR-W01, FR-W80). */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTok] = useState<string | null>(() => getToken())
  const [user, setUser] = useState<User | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [meError, setMeError] = useState<unknown>(null)
  const [meNonce, setMeNonce] = useState(0)
  const navigate = useNavigate()

  const drop = useCallback((why: string | null) => {
    setToken(null)
    setTok(null)
    setUser(null)
    setNotice(why)
  }, [])

  useEffect(() => {
    onUnauthorised(() => drop('Your session has ended. Sign in again.'))
    return () => onUnauthorised(null)
  }, [drop])

  // After a reload: who is this token?
  useEffect(() => {
    if (!token || user) return
    const ctrl = new AbortController()
    api.me(ctrl.signal).then(
      (u) => {
        if (u.role !== 'officer') drop(NOT_OFFICER)
        else setUser(u)
      },
      (e: unknown) => {
        if (ctrl.signal.aborted) return
        if (e instanceof ApiFailure && e.status === 401) return   // handled by onUnauthorised
        setMeError(e)
      },
    )
    return () => ctrl.abort()
  }, [token, user, drop, meNonce])

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username, password)
    if (res.user.role !== 'officer') {
      await api.logout(res.token).catch(() => undefined)        // do not leave a farmer session behind
      throw new Error(NOT_OFFICER)
    }
    setToken(res.token)
    setTok(res.token)
    setUser(res.user)
    setNotice(null)
  }, [])

  const logout = useCallback(async () => {
    await api.logout().catch(() => undefined)
    drop(null)
    navigate('/login', { replace: true })
  }, [drop, navigate])

  const value = useMemo<AuthState>(() => ({
    token, user, notice, meError, retryMe: () => { setMeError(null); setMeNonce((n) => n + 1) }, login, logout,
  }), [token, user, notice, meError, login, logout])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

/** Auth guard: officers only; others go to Login and come back to the same URL afterwards. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const auth = useAuth()
  const location = useLocation()
  if (!auth.token) return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />
  if (!auth.user) {
    return (
      <div className="login-wrap">
        {auth.meError ? <ErrorNotice error={auth.meError} onRetry={auth.retryMe} /> : <Loading label="Signing in" />}
      </div>
    )
  }
  return <>{children}</>
}
