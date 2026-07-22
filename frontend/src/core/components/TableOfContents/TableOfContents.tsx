import { useMemo } from 'react'
import { extractHeadings } from './extractHeadings'
import type { TableOfContentsProps } from './extractHeadings'

export function TableOfContents({
  content,
  contentType = 'html',
  activeHeadingId,
  onHeadingClick,
  className,
  title = 'On this page',
}: TableOfContentsProps) {
  const headings = useMemo(
    () => extractHeadings(content, contentType),
    [content, contentType],
  )

  const rootClassName = ['table-of-contents', className].filter(Boolean).join(' ')

  if (headings.length === 0) {
    return null
  }

  return (
    <nav className={rootClassName} aria-label={title}>
      <p className="table-of-contents__title">{title}</p>
      <ul className="table-of-contents__list">
        {headings.map((heading) => {
          const isActive = activeHeadingId === heading.id
          return (
            <li
              key={heading.id}
              className={`table-of-contents__item table-of-contents__item--level-${heading.level}`}
            >
              <button
                type="button"
                className={
                  isActive
                    ? 'table-of-contents__link table-of-contents__link--active'
                    : 'table-of-contents__link'
                }
                onClick={() => onHeadingClick?.(heading)}
              >
                {heading.text}
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

export type { TocContentType, TocHeading, TableOfContentsProps } from './extractHeadings'
export { extractHeadings, extractHeadingsFromHtml, extractHeadingsFromMarkdown } from './extractHeadings'
