import { sanitizeHtml } from './sanitizeHtml'

export interface HtmlDisplayProps {
  html: string
  className?: string
}

export function HtmlDisplay({ html, className }: HtmlDisplayProps) {
  const sanitized = sanitizeHtml(html)
  if (!sanitized) {
    return null
  }

  return (
    <div
      className={className}
      dangerouslySetInnerHTML={{ __html: sanitized }}
    />
  )
}
