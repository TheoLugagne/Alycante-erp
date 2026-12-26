import { useState, type SubmitEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '@/core/AuthContext'
import { useAppSettings } from '@/core/AppSettingsContext'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.auth.register',
  name: 'Register',
  description: 'Create a new account',
  path: '/register',
  type: 'list',
} as const

export default function Register({ page }: AddonPageProps) {
  const { t } = useTranslation()
  const { register } = useAuth()
  const { registrationAllowed } = useAppSettings()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (event: SubmitEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError(null)

    try {
      await register(name, email, password)
      navigate('/')
    } catch (err) {
      setError(err instanceof Error ? err.message : t('errors.registrationFailed'))
    } finally {
      setSubmitting(false)
    }
  }

  if (!registrationAllowed) {
    return <Navigate to="/login" replace />
  }

  return (
    <div className="auth-page">
      <section className="auth-card">
        <header className="auth-card__header">
          <h1>{page.name ?? t('nav.register')}</h1>
          <p className="auth-card__subtitle">{t('auth.registerSubtitle')}</p>
        </header>

        <form className="auth-form" onSubmit={(event) => void handleSubmit(event)}>
          {error && <p className="auth-form__error">{error}</p>}

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="register-name">
              {t('auth.name')}
            </label>
            <input
              id="register-name"
              className="field-input field-input--char"
              type="text"
              autoComplete="name"
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="register-email">
              {t('auth.email')}
            </label>
            <input
              id="register-email"
              className="field-input field-input--char"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="register-password">
              {t('auth.password')}
            </label>
            <input
              id="register-password"
              className="field-input field-input--char"
              type="password"
              autoComplete="new-password"
              required
              minLength={8}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <p className="auth-form__hint">{t('auth.passwordHint')}</p>
          </div>

          <div className="auth-form__actions">
            <button
              type="submit"
              className="form-actions__btn form-actions__btn--primary"
              disabled={submitting}
            >
              {submitting ? t('auth.creatingAccount') : t('auth.createAccount')}
            </button>
          </div>
        </form>

        <p className="auth-card__footer">
          {t('auth.haveAccount')} <Link to="/login">{t('auth.signIn')}</Link>
        </p>
      </section>
    </div>
  )
}
