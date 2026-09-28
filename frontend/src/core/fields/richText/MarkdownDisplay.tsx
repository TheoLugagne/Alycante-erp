import type { ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkBreaks from 'remark-breaks'
import { preprocessMarkdownWikilinks, resolvePageNameToId } from '../../utils/wikilinks'
import type { WikilinkPageOption } from './WikilinkExtension'

export interface MarkdownDisplayProps {
  markdown: string
  className?: string
  pages?: WikilinkPageOption[]
  onPageSelect?: (pageId: number) => void
}

function WikiLink({
  href,
  children,
  pages,
  onPageSelect,
}: {
  href?: string
  children?: ReactNode
  pages?: WikilinkPageOption[]
  onPageSelect?: (pageId: number) => void
}) {
  const isWikilink = href?.startsWith('wikilink:')
  const isMention = href?.startsWith('page-mention:')

  if (!isWikilink && !isMention) {
    return <a href={href}>{children}</a>
  }

  const pageName = decodeURIComponent(href!.slice(href!.indexOf(':') + 1))
  const handleClick = (event: React.MouseEvent) => {
    event.preventDefault()
    if (!pages || !onPageSelect) {
      return
    }
    const pageId = resolvePageNameToId(pageName, pages)
    if (pageId != null) {
      onPageSelect(Number(pageId))
    }
  }

  return (
    <button
      type="button"
      className={isMention ? 'page-mention markdown-wikilink' : 'markdown-wikilink'}
      onClick={handleClick}
    >
      {children}
    </button>
  )
}

export function MarkdownDisplay({
  markdown,
  className,
  pages,
  onPageSelect,
}: MarkdownDisplayProps) {
  if (!markdown) {
    return null
  }

  const processed = preprocessMarkdownWikilinks(markdown)

  return (
    <div className={className}>
      <ReactMarkdown
        remarkPlugins={[remarkBreaks]}
        urlTransform={(url) => {
          if (url.startsWith('wikilink:') || url.startsWith('page-mention:')) {
            return url
          }
          return url
        }}
        components={{
          a: ({ href, children }) => (
            <WikiLink href={href} pages={pages} onPageSelect={onPageSelect}>
              {children}
            </WikiLink>
          ),
        }}
      >
        {processed}
      </ReactMarkdown>
    </div>
  )
}
