import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '@/core/AuthContext'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.auth.login',
  name: 'Login',
  description: 'Sign in to your account',
  path: '/login',
  type: 'list',
} as const

export default function Login({ page }: AddonPageProps) {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setError(null)

    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-card">
        <header className="auth-card__header">
          <h1>{page.name ?? 'Login'}</h1>
          <p className="auth-card__subtitle">Sign in with your email and password.</p>
        </header>

        <form className="auth-form" onSubmit={(event) => void handleSubmit(event)}>
          {error && <p className="auth-form__error">{error}</p>}

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="login-email">
              Email
            </label>
            <input
              id="login-email"
              className="field-input field-input--char"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="login-password">
              Password
            </label>
            <input
              id="login-password"
              className="field-input field-input--char"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>

          <div className="auth-form__actions">
            <button
              type="submit"
              className="form-actions__btn form-actions__btn--primary"
              disabled={submitting}
            >
              {submitting ? 'Signing in…' : 'Sign in'}
            </button>
          </div>
        </form>

        <p className="auth-card__footer">
          No account yet? <Link to="/register">Create one</Link>
        </p>
      </section>
    </div>
  )
}
