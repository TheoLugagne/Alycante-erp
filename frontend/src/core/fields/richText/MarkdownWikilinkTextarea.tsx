import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from 'react'
import {
  findPageMentionAtCursor,
  findWikilinkAtCursor,
  pageMentionMarkdown,
  resolvePageNameToId,
  wikilinkMarkdown,
} from '../../utils/wikilinks'
import type { WikilinkPageOption } from './WikilinkExtension'

interface ActiveSuggestion {
  kind: 'wikilink' | 'mention'
  query: string
  replaceStart: number
  replaceEnd: number
}

interface MarkdownWikilinkTextareaProps {
  value: string
  onChange: (value: string) => void
  pages?: WikilinkPageOption[]
  onPageSelect?: (pageId: number) => void
  className?: string
  placeholder?: string
  minHeight?: number
}

function filterPages(pages: WikilinkPageOption[], query: string): WikilinkPageOption[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    return pages.slice(0, 12)
  }
  return pages
    .filter((page) => page.name.toLowerCase().includes(normalized))
    .slice(0, 12)
}

function getActiveSuggestion(value: string, cursor: number): ActiveSuggestion | null {
  const before = value.slice(0, cursor)
  const wikilinkMatch = before.match(/\[\[([^\]]*)$/)
  if (wikilinkMatch) {
    const query = wikilinkMatch[1] ?? ''
    return {
      kind: 'wikilink',
      query,
      replaceStart: cursor - query.length - 2,
      replaceEnd: cursor,
    }
  }

  const mentionMatch = before.match(/(?:^|\s)@([^\s@]*)$/)
  if (mentionMatch) {
    const query = mentionMatch[1] ?? ''
    return {
      kind: 'mention',
      query,
      replaceStart: cursor - query.length - 1,
      replaceEnd: cursor,
    }
  }

  return null
}

function getCaretCoordinates(
  textarea: HTMLTextAreaElement,
  position: number,
): { top: number; left: number } {
  const style = window.getComputedStyle(textarea)
  const div = document.createElement('div')
  const properties = [
    'boxSizing',
    'width',
    'fontFamily',
    'fontSize',
    'fontWeight',
    'fontStyle',
    'letterSpacing',
    'textTransform',
    'wordSpacing',
    'textIndent',
    'paddingTop',
    'paddingRight',
    'paddingBottom',
    'paddingLeft',
    'borderTopWidth',
    'borderRightWidth',
    'borderBottomWidth',
    'borderLeftWidth',
    'lineHeight',
  ] as const

  div.style.position = 'absolute'
  div.style.visibility = 'hidden'
  div.style.whiteSpace = 'pre-wrap'
  div.style.wordWrap = 'break-word'
  div.style.overflow = 'hidden'

  for (const property of properties) {
    div.style[property] = style[property]
  }

  div.style.width = `${textarea.clientWidth}px`
  div.textContent = textarea.value.slice(0, position)

  const marker = document.createElement('span')
  marker.textContent = textarea.value.slice(position) || '.'
  div.appendChild(marker)

  document.body.appendChild(div)
  const top = marker.offsetTop - textarea.scrollTop
  const left = marker.offsetLeft - textarea.scrollLeft
  document.body.removeChild(div)

  return { top, left }
}

export function MarkdownWikilinkTextarea({
  value,
  onChange,
  pages = [],
  onPageSelect,
  className,
  placeholder,
  minHeight = 480,
}: MarkdownWikilinkTextareaProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const [cursor, setCursor] = useState(0)
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [menuPosition, setMenuPosition] = useState<{ top: number; left: number } | null>(null)

  const activeSuggestion = useMemo(
    () => getActiveSuggestion(value, cursor),
    [cursor, value],
  )

  const suggestions = useMemo(() => {
    if (!activeSuggestion || pages.length === 0) {
      return []
    }
    return filterPages(pages, activeSuggestion.query)
  }, [activeSuggestion, pages])

  const resize = useCallback(() => {
    const element = textareaRef.current
    if (!element) {
      return
    }
    element.style.height = '0'
    element.style.height = `${Math.max(minHeight, element.scrollHeight)}px`
  }, [minHeight])

  useEffect(() => {
    resize()
  }, [resize, value])

  useEffect(() => {
    window.addEventListener('resize', resize)
    return () => window.removeEventListener('resize', resize)
  }, [resize])

  useEffect(() => {
    setSelectedIndex(0)
  }, [activeSuggestion?.query, activeSuggestion?.kind])

  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea || !activeSuggestion || suggestions.length === 0) {
      setMenuPosition(null)
      return
    }
    const coordinates = getCaretCoordinates(textarea, activeSuggestion.replaceEnd)
    setMenuPosition({
      top: coordinates.top + parseFloat(window.getComputedStyle(textarea).lineHeight || '20'),
      left: coordinates.left,
    })
  }, [activeSuggestion, cursor, suggestions.length, value])

  const applySuggestion = useCallback(
    (page: WikilinkPageOption) => {
      if (!activeSuggestion) {
        return
      }
      const insertion =
        activeSuggestion.kind === 'mention'
          ? pageMentionMarkdown(page.name)
          : wikilinkMarkdown(page.name)
      const nextValue =
        value.slice(0, activeSuggestion.replaceStart) +
        insertion +
        value.slice(activeSuggestion.replaceEnd)
      const nextCursor = activeSuggestion.replaceStart + insertion.length
      onChange(nextValue)
      requestAnimationFrame(() => {
        const textarea = textareaRef.current
        if (!textarea) {
          return
        }
        textarea.focus()
        textarea.setSelectionRange(nextCursor, nextCursor)
        setCursor(nextCursor)
        resize()
      })
    },
    [activeSuggestion, onChange, resize, value],
  )

  const handleKeyDown = useCallback(
    (event: KeyboardEvent<HTMLTextAreaElement>) => {
      if (activeSuggestion && suggestions.length > 0) {
        if (event.key === 'ArrowDown') {
          event.preventDefault()
          setSelectedIndex((current) => (current + 1) % suggestions.length)
          return
        }

        if (event.key === 'ArrowUp') {
          event.preventDefault()
          setSelectedIndex((current) => (current + suggestions.length - 1) % suggestions.length)
          return
        }

        if (event.key === 'Enter' || event.key === 'Tab') {
          event.preventDefault()
          const page = suggestions[selectedIndex]
          if (page) {
            applySuggestion(page)
          }
          return
        }

        if (event.key === 'Escape') {
          event.preventDefault()
          setMenuPosition(null)
          return
        }
      }
    },
    [activeSuggestion, applySuggestion, selectedIndex, suggestions],
  )

  const handleClick = useCallback(
    (event: React.MouseEvent<HTMLTextAreaElement>) => {
      const cursor = event.currentTarget.selectionStart ?? 0
      setCursor(cursor)

      if (!onPageSelect || pages.length === 0) {
        return
      }
      if (!event.metaKey && !event.ctrlKey) {
        return
      }

      const wikilink = findWikilinkAtCursor(value, cursor)
      const mention = wikilink ? null : findPageMentionAtCursor(value, cursor)
      const pageName = wikilink?.pageName ?? mention?.pageName
      if (!pageName) {
        return
      }

      event.preventDefault()
      const pageId = resolvePageNameToId(pageName, pages)
      if (pageId != null) {
        onPageSelect(Number(pageId))
      }
    },
    [onPageSelect, pages, value],
  )

  const showMenu = Boolean(activeSuggestion && suggestions.length > 0 && menuPosition)

  return (
    <div className="wikilink-textarea">
      <textarea
        ref={textareaRef}
        className={className}
        value={value}
        placeholder={placeholder}
        rows={1}
        onClick={handleClick}
        onKeyUp={(event) => setCursor(event.currentTarget.selectionStart ?? 0)}
        onSelect={(event) => setCursor(event.currentTarget.selectionStart ?? 0)}
        onKeyDown={handleKeyDown}
        onChange={(event) => {
          onChange(event.target.value)
          setCursor(event.target.selectionStart ?? 0)
          requestAnimationFrame(resize)
        }}
      />
      {showMenu && menuPosition ? (
        <div
          className="html-slash-menu wikilink-textarea__menu"
          role="listbox"
          style={{ top: menuPosition.top, left: menuPosition.left }}
        >
          {suggestions.map((page, index) => (
            <button
              key={String(page.id)}
              type="button"
              className={
                index === selectedIndex
                  ? 'html-slash-menu__item html-slash-menu__item--active'
                  : 'html-slash-menu__item'
              }
              role="option"
              aria-selected={index === selectedIndex}
              onMouseDown={(event) => {
                event.preventDefault()
                applySuggestion(page)
              }}
            >
              <span className="html-slash-menu__title">
                {page.icon ? `${page.icon} ${page.name}` : page.name}
              </span>
              <span className="html-slash-menu__description">
                {activeSuggestion?.kind === 'mention' ? 'Page mention' : 'Wikilink'}
              </span>
            </button>
          ))}
        </div>
      ) : null}
      {showMenu && suggestions.length === 0 ? (
        <div
          className="html-slash-menu wikilink-textarea__menu"
          style={{ top: menuPosition?.top, left: menuPosition?.left }}
        >
          <p className="html-slash-menu__empty">No pages found</p>
        </div>
      ) : null}
    </div>
  )
}
