export const PREVIEW_MAX_LENGTH = 120

export function truncatePreview(text: string, maxLength = PREVIEW_MAX_LENGTH): string {
  const normalized = text.trim()
  if (normalized.length <= maxLength) {
    return normalized
  }

  return `${normalized.slice(0, maxLength).trimEnd()}…`
}

export function htmlToPlainText(html: string): string {
  if (!html) {
    return ''
  }

  const doc = new DOMParser().parseFromString(html, 'text/html')
  return (doc.body.textContent ?? '').replace(/\s+/g, ' ').trim()
}

export function markdownToPlainText(markdown: string): string {
  if (!markdown) {
    return ''
  }

  return markdown
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/\*\*(.+?)\*\*/g, '$1')
    .replace(/\*(.+?)\*/g, '$1')
    .replace(/_(.+?)_/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/\s+/g, ' ')
    .trim()
}

export function htmlPreview(html: string, maxLength = PREVIEW_MAX_LENGTH): string {
  return truncatePreview(htmlToPlainText(html), maxLength)
}

export function markdownPreview(markdown: string, maxLength = PREVIEW_MAX_LENGTH): string {
  return truncatePreview(markdownToPlainText(markdown), maxLength)
}
