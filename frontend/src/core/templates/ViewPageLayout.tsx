import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import type { ViewPageLayoutProps } from './types'

export function ViewPageLayout({
  moduleTitle,
  title,
  subtitle,
  backLink,
  toolbar,
  actionBar,
  status,
  children,
  className,
}: ViewPageLayoutProps) {
  const { t } = useTranslation()
  const showModuleHeader = moduleTitle != null && moduleTitle.length > 0
  const titleTag = showModuleHeader ? 'h2' : 'h1'
  const TitleTag = titleTag as 'h1' | 'h2'
  const showPageHeader = backLink || title || subtitle || toolbar || actionBar

  return (
    <section className={['model-page', className].filter(Boolean).join(' ')}>
      {showModuleHeader && (
        <header className="model-page__header">
          <h1>{moduleTitle}</h1>
        </header>
      )}

      {showPageHeader && (
        <header
          className={[
            'model-page__header',
            actionBar != null ? 'model-page__header--with-actions' : '',
          ]
            .filter(Boolean)
            .join(' ')}
        >
          <div className="model-page__header-main">
            {backLink && (
              <p className="model-page__back">
                <Link to={backLink.to}>{backLink.label ?? t('nav.backToList')}</Link>
              </p>
            )}
            {subtitle && <p className="model-page__subtitle">{subtitle}</p>}
            <TitleTag className="model-page__model-name">{title}</TitleTag>
            {toolbar}
          </div>
          {actionBar}
        </header>
      )}

      {status}

      {children}
    </section>
  )
}
