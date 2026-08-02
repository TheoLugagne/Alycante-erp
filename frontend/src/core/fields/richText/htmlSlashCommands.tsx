import type { Editor, Range } from '@tiptap/core'
import { Extension } from '@tiptap/core'
import { PluginKey } from '@tiptap/pm/state'
import { ReactRenderer } from '@tiptap/react'
import Suggestion, { type SuggestionProps } from '@tiptap/suggestion'
import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useState,
} from 'react'
import { filterSlashCommandMenuItems } from './slashCommandExecutors'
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

    useEffect(() => {
      setSelectedIndex(0)
    }, [items])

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

export function createHtmlSlashCommandsExtension(
  getCommands: () => readonly HtmlSlashCommandItem[],
) {
  return Extension.create({
    name: 'htmlSlashCommands',

    addProseMirrorPlugins() {
      return [
        Suggestion<HtmlSlashCommandItem, HtmlSlashCommandItem>({
          pluginKey: new PluginKey('htmlSlashCommands'),
          editor: this.editor,
          char: '/',
          startOfLine: false,
          allowSpaces: false,
          items: ({ query }: { query: string }) =>
            filterSlashCommandMenuItems(getCommands(), query),
          command: ({
            editor,
            range,
            props,
          }: {
            editor: Editor
            range: Range
            props: HtmlSlashCommandItem
          }) => {
            props.command({ editor, range })
          },
          render: () => {
            let reactRenderer: ReactRenderer | null = null
            let unmountPopup: (() => void) | null = null

            return {
              onStart: (props: SuggestionProps<HtmlSlashCommandItem, HtmlSlashCommandItem>) => {
                reactRenderer = new ReactRenderer(SlashCommandList, {
                  props,
                  editor: props.editor,
                })
                unmountPopup = props.mount(reactRenderer.element)
              },
              onUpdate: (props: SuggestionProps<HtmlSlashCommandItem, HtmlSlashCommandItem>) => {
                reactRenderer?.updateProps(props)
              },
              onKeyDown: (props: { event: KeyboardEvent }) => {
                if (props.event.key === 'Escape') {
                  return true
                }
                const listRef = reactRenderer?.ref as SlashCommandListRef | null
                return listRef?.onKeyDown(props.event) ?? false
              },
              onExit: () => {
                unmountPopup?.()
                reactRenderer?.destroy()
                reactRenderer = null
                unmountPopup = null
              },
            }
          },
        }),
      ]
    },
  })
}
