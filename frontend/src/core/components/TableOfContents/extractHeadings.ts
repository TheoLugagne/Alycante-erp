export interface TocHeading {
  id: string
  level: 1 | 2 | 3
  text: string
}

export type TocContentType = 'html' | 'markdown' | 'text'

export interface TableOfContentsProps {
  content: string
  contentType?: TocContentType
  activeHeadingId?: string | null
  onHeadingClick?: (heading: TocHeading) => void
  className?: string
  title?: string
}

function slugifyHeading(text: string, index: number): string {
  const slug = text
    .trim()
    .toLowerCase()
    .replace(/[^\w\s-]/g, '')
    .replace(/\s+/g, '-')
  return slug ? `${slug}-${index}` : `heading-${index}`
}

export function extractHeadingsFromMarkdown(content: string): TocHeading[] {
  const headings: TocHeading[] = []
  const lines = content.split('\n')

  for (const line of lines) {
    const match = /^(#{1,3})\s+(.+)$/.exec(line.trim())
    if (!match) {
      continue
    }
    const level = match[1].length as 1 | 2 | 3
    const text = match[2].replace(/\s+#*$/, '').trim()
    if (!text) {
      continue
    }
    headings.push({
      id: slugifyHeading(text, headings.length),
      level,
      text,
    })
  }

  return headings
}

export function extractHeadingsFromHtml(content: string): TocHeading[] {
  const headings: TocHeading[] = []
  const pattern = /<(h[1-3])\b[^>]*>([\s\S]*?)<\/\1>/gi
  let match: RegExpExecArray | null

  while ((match = pattern.exec(content)) !== null) {
    const tag = match[1]?.toLowerCase()
    const text = match[2]?.replace(/<[^>]+>/g, '').trim() ?? ''
    if (!text || !tag) {
      continue
    }
    const level = Number(tag.slice(1)) as 1 | 2 | 3
    headings.push({
      id: slugifyHeading(text, headings.length),
      level,
      text,
    })
  }

  return headings
}

export function extractHeadings(content: string, contentType: TocContentType = 'html'): TocHeading[] {
  if (contentType === 'markdown') {
    return extractHeadingsFromMarkdown(content)
  }
  if (contentType === 'html') {
    return extractHeadingsFromHtml(content)
  }
  return []
}
