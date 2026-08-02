import DOMPurify from 'dompurify'

/** Keep in sync with alycante/tools/html_sanitize.py allowlist. */
export const ALLOWED_TAGS = [
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'p',
  'br',
  'hr',
  'strong',
  'b',
  'em',
  'i',
  'u',
  's',
  'del',
  'sub',
  'sup',
  'ul',
  'ol',
  'li',
  'a',
  'blockquote',
  'pre',
  'code',
  'span',
  'div',
  'details',
  'summary',
] as const

export const ALLOWED_ATTR = [
  'class',
  'href',
  'title',
  'target',
  'rel',
  'data-wikilink',
  'data-page-mention',
  'data-embedded-database-id',
  'data-callout',
  'data-type',
  'data-checked',
  'contenteditable',
] as const

export const ALLOWED_PROTOCOLS = ['http', 'https', 'mailto', 'tel'] as const

const ALLOWED_URI_REGEXP = new RegExp(
  `^(?:${ALLOWED_PROTOCOLS.join('|')}):`,
  'i',
)

export function sanitizeHtml(value: string): string {
  if (!value) {
    return ''
  }

  return DOMPurify.sanitize(value, {
    ALLOWED_TAGS: [...ALLOWED_TAGS],
    ALLOWED_ATTR: [...ALLOWED_ATTR],
    ALLOWED_URI_REGEXP,
  })
}
