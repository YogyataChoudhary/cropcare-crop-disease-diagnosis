import { useState } from 'react'
import type { FormEvent } from 'react'
import { AlertTriangle, Sprout } from 'lucide-react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiFailure } from '../api'
import { Button } from '../components/Button'
import { Banner } from '../components/EmptyState'
import { NOT_OFFICER, useAuth } from '../lib/auth'

/** W1 Login (FR-W01): username and password; officers only. */
export default function Login() {
  const auth = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (auth.token && auth.user) return <Navigate to={from} replace />

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!username.trim() || !password) {
      setError('Enter your username and password.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await auth.login(username.trim(), password)
      navigate(from, { replace: true })
    } catch (err) {
      if (err instanceof ApiFailure) {
        setError(err.status === 401 ? 'Wrong username or password.' : err.status === 0 ? err.message
          : `Sign-in failed: ${err.message}`)
      } else {
        setError(err instanceof Error && err.message === NOT_OFFICER ? NOT_OFFICER : 'Sign-in failed.')
      }
      setPassword('')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-card">
        <div className="wordmark"><Sprout size={40} strokeWidth={1.9} aria-hidden />CropCare</div>
        <div className="page-sub">Officer portal</div>
        {auth.notice && !error && <div style={{ marginTop: 18 }}><Banner>{auth.notice}</Banner></div>}
        <form onSubmit={submit} noValidate>
          <label className="field">
            <span className="field-label">Username</span>
            <input className="input" name="username" autoComplete="username" autoFocus value={username}
              onChange={(e) => setUsername(e.target.value)} />
          </label>
          <label className="field">
            <span className="field-label">Password</span>
            <input className="input" name="password" type="password" autoComplete="current-password" value={password}
              onChange={(e) => setPassword(e.target.value)} />
          </label>
          {error && <div className="field-error" role="alert"><AlertTriangle size={16} aria-hidden />{error}</div>}
          <Button type="submit" loading={busy}>Sign in</Button>
        </form>
      </div>
    </div>
  )
}
