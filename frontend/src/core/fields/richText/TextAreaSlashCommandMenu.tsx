import { useEffect, useRef } from 'react'
import type { TextAreaSlashCommandItem } from './slashCommandTypes'

interface TextAreaSlashCommandMenuProps {
  items: TextAreaSlashCommandItem[]
  selectedIndex: number
  position: { top: number; left: number }
  onSelect: (item: TextAreaSlashCommandItem) => void
  emptyMessage?: string
}

export function TextAreaSlashCommandMenu({
  items,
  selectedIndex,
  position,
  onSelect,
  emptyMessage = 'No commands found',
}: TextAreaSlashCommandMenuProps) {
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([])

  useEffect(() => {
    itemRefs.current[selectedIndex]?.scrollIntoView({ block: 'nearest' })
  }, [selectedIndex])

  if (items.length === 0) {
    return (
      <div
        className="html-slash-menu wikilink-textarea__menu"
        role="listbox"
        style={{ top: position.top, left: position.left }}
      >
        <p className="html-slash-menu__empty">{emptyMessage}</p>
      </div>
    )
  }

  return (
    <div
      className="html-slash-menu wikilink-textarea__menu"
      role="listbox"
      style={{ top: position.top, left: position.left }}
    >
      {items.map((item, index) => (
        <button
          key={item.actionKey}
          ref={(element) => {
            itemRefs.current[index] = element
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
            onSelect(item)
          }}
        >
          <span className="html-slash-menu__title">{item.title}</span>
          <span className="html-slash-menu__description">{item.description}</span>
        </button>
      ))}
    </div>
  )
}
