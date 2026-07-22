export interface WikilinkMatch {
  raw: string
  pageName: string
  alias: string | null
  start: number
  end: number
}

export interface PageMentionMatch {
  raw: string
  pageName: string
  start: number
  end: number
}

const WIKILINK_PATTERN = /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g
const PAGE_MENTION_PATTERN = /@([^\s@][^\s@]*)/g

function resetRegex(regex: RegExp): void {
  regex.lastIndex = 0
}

export function extractWikilinksFromMarkdown(content: string): WikilinkMatch[] {
  const matches: WikilinkMatch[] = []
  resetRegex(WIKILINK_PATTERN)

  let match: RegExpExecArray | null
  while ((match = WIKILINK_PATTERN.exec(content)) !== null) {
    const pageName = match[1]?.trim() ?? ''
    if (!pageName) {
      continue
    }
    const alias = match[2]?.trim() ?? null
    matches.push({
      raw: match[0],
      pageName,
      alias,
      start: match.index,
      end: match.index + match[0].length,
    })
  }

  return matches
}

export function extractPageMentionsFromMarkdown(content: string): PageMentionMatch[] {
  const matches: PageMentionMatch[] = []
  resetRegex(PAGE_MENTION_PATTERN)

  let match: RegExpExecArray | null
  while ((match = PAGE_MENTION_PATTERN.exec(content)) !== null) {
    const pageName = match[1]?.trim() ?? ''
    if (!pageName) {
      continue
    }
    matches.push({
      raw: match[0],
      pageName,
      start: match.index,
      end: match.index + match[0].length,
    })
  }

  return matches
}

function decodeHtmlEntities(value: string): string {
  return value
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
}

function extractFromHtmlAttribute(
  content: string,
  attribute: string,
): Array<{ pageName: string; raw: string }> {
  const pattern = new RegExp(
    `<[^>]+\\s${attribute}\\s*=\\s*("([^"]*)"|'([^']*)')[^>]*>`,
    'gi',
  )
  const matches: Array<{ pageName: string; raw: string }> = []
  let match: RegExpExecArray | null

  while ((match = pattern.exec(content)) !== null) {
    const pageName = decodeHtmlEntities(match[2] ?? match[3] ?? '').trim()
    if (!pageName) {
      continue
    }
    matches.push({ pageName, raw: match[0] })
  }

  return matches
}

export function extractWikilinksFromHtml(content: string): WikilinkMatch[] {
  const matches: WikilinkMatch[] = []

  for (const item of extractFromHtmlAttribute(content, 'data-wikilink')) {
    matches.push({
      raw: item.raw,
      pageName: item.pageName,
      alias: null,
      start: -1,
      end: -1,
    })
  }

  const anchorPattern =
    /<a\b[^>]*data-wikilink\s*=\s*("([^"]*)"|'([^']*)')[^>]*>([\s\S]*?)<\/a>/gi
  let match: RegExpExecArray | null
  while ((match = anchorPattern.exec(content)) !== null) {
    const pageName = decodeHtmlEntities(match[2] ?? match[3] ?? '').trim()
    if (!pageName) {
      continue
    }
    const aliasText = match[4]?.replace(/<[^>]+>/g, '').trim() ?? null
    matches.push({
      raw: match[0],
      pageName,
      alias: aliasText,
      start: match.index,
      end: match.index + match[0].length,
    })
  }

  return matches
}

export function extractPageMentionsFromHtml(content: string): PageMentionMatch[] {
  return extractFromHtmlAttribute(content, 'data-page-mention').map((item) => ({
    raw: item.raw,
    pageName: item.pageName,
    start: -1,
    end: -1,
  }))
}

export function extractLinkedPageNames(content: string, contentType: 'markdown' | 'html' | 'text'): string[] {
  const names = new Set<string>()

  if (contentType === 'markdown') {
    for (const link of extractWikilinksFromMarkdown(content)) {
      names.add(link.pageName)
    }
    for (const mention of extractPageMentionsFromMarkdown(content)) {
      names.add(mention.pageName)
    }
    return [...names]
  }

  if (contentType === 'html') {
    for (const link of extractWikilinksFromHtml(content)) {
      names.add(link.pageName)
    }
    for (const mention of extractPageMentionsFromHtml(content)) {
      names.add(mention.pageName)
    }
    return [...names]
  }

  return []
}

export function resolvePageNameToId(
  pageName: string,
  pages: Array<{ id: number | string; name: string }>,
): number | string | null {
  const normalized = pageName.trim().toLowerCase()
  const match = pages.find((page) => page.name.trim().toLowerCase() === normalized)
  return match?.id ?? null
}

export function wikilinkMarkdown(pageName: string, alias?: string | null): string {
  const trimmed = pageName.trim()
  if (!trimmed) {
    return ''
  }
  if (alias && alias.trim() && alias.trim() !== trimmed) {
    return `[[${trimmed}|${alias.trim()}]]`
  }
  return `[[${trimmed}]]`
}

export function pageMentionMarkdown(pageName: string): string {
  const trimmed = pageName.trim()
  return trimmed ? `@${trimmed}` : ''
}

export function wikilinkHtml(pageName: string, label?: string | null): string {
  const trimmed = pageName.trim()
  if (!trimmed) {
    return ''
  }
  const text = label?.trim() || trimmed
  return `<a href="#" data-wikilink="${trimmed}">${text}</a>`
}

export function pageMentionHtml(pageName: string): string {
  const trimmed = pageName.trim()
  if (!trimmed) {
    return ''
  }
  return `<span data-page-mention="${trimmed}">@${trimmed}</span>`
}
