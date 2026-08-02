import type { SuggestionProps } from '@tiptap/suggestion'
import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from 'react'
import type { HtmlSlashCommandItem } from './slashCommandTypes'

export interface SlashCommandListRef {
  onKeyDown: (event: KeyboardEvent) => boolean
}

type SlashCommandListProps = Pick<
  SuggestionProps<HtmlSlashCommandItem, HtmlSlashCommandItem>,
  'items' | 'command'
>

export const SlashCommandList = forwardRef<SlashCommandListRef, SlashCommandListProps>(
  function SlashCommandList({ items, command }, ref) {
    const [selectedIndex, setSelectedIndex] = useState(0)
    const itemRefs = useRef<Array<HTMLButtonElement | null>>([])

    useEffect(() => {
      setSelectedIndex(0)
    }, [items])

    useEffect(() => {
      itemRefs.current[selectedIndex]?.scrollIntoView({ block: 'nearest' })
    }, [selectedIndex])

    useImperativeHandle(ref, () => ({
      onKeyDown: (event: KeyboardEvent) => {
        if (event.key === 'ArrowUp') {
          event.preventDefault()
          setSelectedIndex((current) => (current + items.length - 1) % items.length)
          return true
        }

        if (event.key === 'ArrowDown') {
          event.preventDefault()
          setSelectedIndex((current) => (current + 1) % items.length)
          return true
        }

        if (event.key === 'Enter') {
          event.preventDefault()
          const item = items[selectedIndex]
          if (item) {
            command(item)
          }
          return true
        }

        return false
      },
    }))

    if (items.length === 0) {
      return (
        <div className="html-slash-menu">
          <p className="html-slash-menu__empty">No commands found</p>
        </div>
      )
    }

    return (
      <div className="html-slash-menu" role="listbox">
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
            onClick={() => command(item)}
          >
            <span className="html-slash-menu__title">{item.title}</span>
            <span className="html-slash-menu__description">{item.description}</span>
          </button>
        ))}
      </div>
    )
  },
)
