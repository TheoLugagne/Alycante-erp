import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type KeyboardEvent,
  type RefObject,
} from 'react'
import { filterSlashCommandMenuItems } from './slashCommandExecutors'
import type { TextAreaSlashCommandItem } from './slashCommandTypes'
import { getActiveSlashSuggestion, getCaretCoordinates } from './textareaCaretUtils'

interface UseTextAreaSlashMenuOptions {
  value: string
  cursor: number
  slashCommands: readonly TextAreaSlashCommandItem[]
  textareaRef: RefObject<HTMLTextAreaElement | null>
  onChange: (value: string) => void
  onCursorChange: (cursor: number) => void
  resize: () => void
}

export function useTextAreaSlashMenu({
  value,
  cursor,
  slashCommands,
  textareaRef,
  onChange,
  onCursorChange,
  resize,
}: UseTextAreaSlashMenuOptions) {
  const [selectedIndex, setSelectedIndex] = useState(0)
  const [menuPosition, setMenuPosition] = useState<{ top: number; left: number } | null>(null)
  const [dismissed, setDismissed] = useState(false)

  const activeSlash = useMemo(() => {
    if (slashCommands.length === 0 || dismissed) {
      return null
    }
    return getActiveSlashSuggestion(value, cursor)
  }, [cursor, dismissed, slashCommands.length, value])

  const filteredCommands = useMemo(() => {
    if (!activeSlash) {
      return []
    }
    return filterSlashCommandMenuItems(slashCommands, activeSlash.query)
  }, [activeSlash, slashCommands])

  useEffect(() => {
    setSelectedIndex(0)
    setDismissed(false)
  }, [activeSlash?.query])

  useEffect(() => {
    const textarea = textareaRef.current
    if (!textarea || !activeSlash) {
      setMenuPosition(null)
      return
    }

    const coordinates = getCaretCoordinates(textarea, activeSlash.replaceEnd)
    setMenuPosition({
      top: coordinates.top + parseFloat(window.getComputedStyle(textarea).lineHeight || '20'),
      left: coordinates.left,
    })
  }, [activeSlash, cursor, textareaRef, value])

  const applyCommand = useCallback(
    (item: TextAreaSlashCommandItem) => {
      if (!activeSlash) {
        return
      }

      const insertPos = activeSlash.replaceStart
      const nextValue = value.slice(0, insertPos) + value.slice(activeSlash.replaceEnd)

      item.command({
        insertText: (text: string) => {
          const finalValue = nextValue.slice(0, insertPos) + text + nextValue.slice(insertPos)
          const nextCursor = insertPos + text.length
          onChange(finalValue)
          requestAnimationFrame(() => {
            const textarea = textareaRef.current
            if (!textarea) {
              return
            }
            textarea.focus()
            textarea.setSelectionRange(nextCursor, nextCursor)
            onCursorChange(nextCursor)
            resize()
          })
        },
      })
    },
    [activeSlash, onChange, onCursorChange, resize, textareaRef, value],
  )

  const handleKeyDown = useCallback(
    (event: KeyboardEvent<HTMLTextAreaElement>): boolean => {
      if (!activeSlash || filteredCommands.length === 0) {
        return false
      }

      if (event.key === 'ArrowDown') {
        event.preventDefault()
        setSelectedIndex((current) => (current + 1) % filteredCommands.length)
        return true
      }

      if (event.key === 'ArrowUp') {
        event.preventDefault()
        setSelectedIndex(
          (current) => (current + filteredCommands.length - 1) % filteredCommands.length,
        )
        return true
      }

      if (event.key === 'Enter' || event.key === 'Tab') {
        event.preventDefault()
        const item = filteredCommands[selectedIndex]
        if (item) {
          applyCommand(item)
        }
        return true
      }

      if (event.key === 'Escape') {
        event.preventDefault()
        setDismissed(true)
        setMenuPosition(null)
        return true
      }

      return false
    },
    [activeSlash, applyCommand, filteredCommands, selectedIndex],
  )

  const showMenu = Boolean(activeSlash && menuPosition)

  return {
    activeSlash,
    filteredCommands,
    selectedIndex,
    menuPosition,
    showMenu,
    applyCommand,
    handleKeyDown,
  }
}
