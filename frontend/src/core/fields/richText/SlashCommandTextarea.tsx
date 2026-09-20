import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react'
import { TextAreaSlashCommandMenu } from './TextAreaSlashCommandMenu'
import type { TextAreaSlashCommandItem } from './slashCommandTypes'
import { useTextAreaSlashMenu } from './useTextAreaSlashMenu'

interface SlashCommandTextareaProps {
  value: string
  onChange: (value: string) => void
  slashCommands?: readonly TextAreaSlashCommandItem[]
  className?: string
  placeholder?: string
  minHeight?: number
  readOnly?: boolean
}

export function SlashCommandTextarea({
  value,
  onChange,
  slashCommands = [],
  className,
  placeholder,
  minHeight = 480,
  readOnly = false,
}: SlashCommandTextareaProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const [cursor, setCursor] = useState(0)

  const resize = useCallback(() => {
    const element = textareaRef.current
    if (!element) {
      return
    }
    element.style.height = '0'
    element.style.height = `${Math.max(minHeight, element.scrollHeight)}px`
  }, [minHeight])

  const {
    filteredCommands,
    selectedIndex,
    menuPosition,
    showMenu,
    applyCommand,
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

  return (
    <div className="wikilink-textarea">
      <textarea
        ref={textareaRef}
        className={className}
        value={value}
        placeholder={placeholder}
        rows={1}
        readOnly={readOnly}
        onKeyUp={(event) => setCursor(event.currentTarget.selectionStart ?? 0)}
        onSelect={(event) => setCursor(event.currentTarget.selectionStart ?? 0)}
        onKeyDown={(event) => {
          handleSlashKeyDown(event)
        }}
        onChange={(event) => {
          onChange(event.target.value)
          setCursor(event.target.selectionStart ?? 0)
          requestAnimationFrame(resize)
        }}
      />
      {showMenu && menuPosition && !readOnly ? (
        <TextAreaSlashCommandMenu
          items={filteredCommands}
          selectedIndex={selectedIndex}
          position={menuPosition}
          onSelect={applyCommand}
        />
      ) : null}
    </div>
  )
}
