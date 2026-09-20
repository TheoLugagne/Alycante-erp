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
import { TextAreaSlashCommandMenu } from './TextAreaSlashCommandMenu'
import type { TextAreaSlashCommandItem } from './slashCommandTypes'
import { getCaretCoordinates } from './textareaCaretUtils'
import { useTextAreaSlashMenu } from './useTextAreaSlashMenu'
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
  slashCommands?: readonly TextAreaSlashCommandItem[]
  className?: string
  placeholder?: string
  minHeight?: number
  readOnly?: boolean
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

export function MarkdownWikilinkTextarea({
  value,
  onChange,
  pages = [],
  onPageSelect,
  slashCommands = [],
  className,
  placeholder,
  minHeight = 480,
  readOnly = false,
}: MarkdownWikilinkTextareaProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const wikilinkItemRefs = useRef<Array<HTMLButtonElement | null>>([])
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

  const {
    filteredCommands: slashFilteredCommands,
    selectedIndex: slashSelectedIndex,
    menuPosition: slashMenuPosition,
    showMenu: showSlashMenu,
    applyCommand: applySlashCommand,
    handleKeyDown: handleSlashKeyDown,
  } = useTextAreaSlashMenu({
    value,
    cursor,
    slashCommands,
    textareaRef,
    onChange,
    onCursorChange: setCursor,
    resize,
  })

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
    wikilinkItemRefs.current[selectedIndex]?.scrollIntoView({ block: 'nearest' })
  }, [selectedIndex])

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
      if (handleSlashKeyDown(event)) {
        return
      }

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
    [activeSuggestion, applySuggestion, handleSlashKeyDown, selectedIndex, suggestions],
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

  const showWikilinkMenu = Boolean(
    !showSlashMenu && activeSuggestion && suggestions.length > 0 && menuPosition,
  )

  return (
    <div className="wikilink-textarea">
      <textarea
        ref={textareaRef}
        className={className}
        value={value}
        placeholder={placeholder}
        rows={1}
        readOnly={readOnly}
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
      {showSlashMenu && slashMenuPosition && !readOnly ? (
        <TextAreaSlashCommandMenu
          items={slashFilteredCommands}
          selectedIndex={slashSelectedIndex}
          position={slashMenuPosition}
          onSelect={applySlashCommand}
        />
      ) : null}
      {showWikilinkMenu && menuPosition && !readOnly ? (
        <div
          className="html-slash-menu wikilink-textarea__menu"
          role="listbox"
          style={{ top: menuPosition.top, left: menuPosition.left }}
        >
          {suggestions.map((page, index) => (
            <button
              key={String(page.id)}
              ref={(element) => {
                wikilinkItemRefs.current[index] = element
              }}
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
      {showWikilinkMenu && suggestions.length === 0 ? (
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
