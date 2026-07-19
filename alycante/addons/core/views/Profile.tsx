import { useEffect, useState, type SubmitEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate } from 'react-router-dom'
import { useAuth } from '@/core/AuthContext'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'core.auth.profile',
  name: 'Profile',
  description: 'Manage your account',
  path: '/profile',
  type: 'list',
} as const

export default function Profile({ page }: AddonPageProps) {
  const { t } = useTranslation()
  const { user, loading, updateProfile } = useAuth()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (user) {
      setName(user.name)
      setEmail(user.email)
      setPassword('')
    }
  }, [user])

  if (loading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  const handleSubmit = async (event: SubmitEvent) => {
    event.preventDefault()
    setSubmitting(true)
    setError(null)
    setSuccess(null)

    const payload: { name: string; email: string; password?: string } = {
      name,
      email,
    }
    if (password) {
      payload.password = password
    }

    try {
      await updateProfile(payload)
      setPassword('')
      setSuccess(t('auth.profileUpdated'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('errors.failedUpdateProfile'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page auth-page--wide">
      <section className="auth-card">
        <header className="auth-card__header">
          <h1>{page.name ?? t('nav.profile')}</h1>
          <p className="auth-card__subtitle">{t('auth.profileSubtitle')}</p>
        </header>

        <form className="auth-form" onSubmit={(event) => void handleSubmit(event)}>
          {error && <p className="auth-form__error">{error}</p>}
          {success && <p className="auth-form__success">{success}</p>}

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="profile-name">
              {t('auth.name')}
            </label>
            <input
              id="profile-name"
              className="field-input field-input--char"
              type="text"
              autoComplete="name"
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="profile-email">
              {t('auth.email')}
            </label>
            <input
              id="profile-email"
              className="field-input field-input--char"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>

          <div className="auth-form__row">
            <label className="auth-form__label" htmlFor="profile-password">
              {t('auth.newPassword')}
            </label>
            <input
              id="profile-password"
              className="field-input field-input--char"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <p className="auth-form__hint">{t('auth.keepPasswordHint')}</p>
          </div>

          <div className="auth-form__actions">
            <button
              type="submit"
              className="form-actions__btn form-actions__btn--primary"
              disabled={submitting}
            >
              {submitting ? t('actions.saving') : t('auth.saveChanges')}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
