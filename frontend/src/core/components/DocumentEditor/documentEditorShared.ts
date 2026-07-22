export function contentFieldForType(contentType: unknown): string {
  if (contentType === 'html') return 'content_html'
  if (contentType === 'markdown') return 'content_markdown'
  return 'content_text'
}
