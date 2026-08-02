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
import { normalizeEditorLinkUrl } from './editorLinkUtils'

export interface SlashCommandItem {
  title: string
  description: string
  keywords?: string[]
  command: (props: { editor: Editor; range: Range }) => void
}

export const htmlSlashCommands: SlashCommandItem[] = [
  {
    title: 'Heading 1',
    description: 'Large section heading',
    keywords: ['h1', 'heading'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).setHeading({ level: 1 }).run()
    },
  },
  {
    title: 'Heading 2',
    description: 'Medium section heading',
    keywords: ['h2', 'heading'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).setHeading({ level: 2 }).run()
    },
  },
  {
    title: 'Heading 3',
    description: 'Small section heading',
    keywords: ['h3', 'heading'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).setHeading({ level: 3 }).run()
    },
  },
  {
    title: 'Bullet list',
    description: 'Create a simple bullet list',
    keywords: ['ul', 'list'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).toggleBulletList().run()
    },
  },
  {
    title: 'Numbered list',
    description: 'Create a numbered list',
    keywords: ['ol', 'list'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).toggleOrderedList().run()
    },
  },
  {
    title: 'Quote',
    description: 'Capture a quote',
    keywords: ['blockquote'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).toggleBlockquote().run()
    },
  },
  {
    title: 'Code block',
    description: 'Insert a code block',
    keywords: ['code'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).toggleCodeBlock().run()
    },
  },
  {
    title: 'Divider',
    description: 'Visual divider line',
    keywords: ['hr', 'line'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).setHorizontalRule().run()
    },
  },
  {
    title: 'Link',
    description: 'Insert a hyperlink',
    keywords: ['url', 'anchor', 'href'],
    command: ({ editor, range }) => {
      const url = window.prompt('Link URL', 'https://')
      if (url === null || url.trim() === '') {
        return
      }
      const href = normalizeEditorLinkUrl(url)
      const label = url.trim()
      editor
        .chain()
        .focus()
        .deleteRange(range)
        .insertContent(`<a href="${href}">${label}</a>`)
        .run()
    },
  },
]

const registeredSlashCommands: SlashCommandItem[] = []

export function registerSlashCommands(items: readonly SlashCommandItem[]): void {
  registeredSlashCommands.push(...items)
}

export function getRegisteredSlashCommands(): readonly SlashCommandItem[] {
  return registeredSlashCommands
}

export function clearRegisteredSlashCommands(): void {
  registeredSlashCommands.length = 0
}

function allSlashCommands(): SlashCommandItem[] {
  return [...htmlSlashCommands, ...registeredSlashCommands]
}

function filterSlashCommands(query: string): SlashCommandItem[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    return allSlashCommands()
  }

  return allSlashCommands().filter((item) => {
    const haystack = [item.title, item.description, ...(item.keywords ?? [])]
      .join(' ')
      .toLowerCase()
    return haystack.includes(normalized)
  })
}

export interface SlashCommandListRef {
  onKeyDown: (event: KeyboardEvent) => boolean
}

type SlashCommandListProps = Pick<
  SuggestionProps<SlashCommandItem, SlashCommandItem>,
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
            key={item.title}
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

export function createHtmlSlashCommandsExtension() {
  return Extension.create({
    name: 'htmlSlashCommands',

    addProseMirrorPlugins() {
      return [
        Suggestion<SlashCommandItem, SlashCommandItem>({
          pluginKey: new PluginKey('htmlSlashCommands'),
          editor: this.editor,
          char: '/',
          startOfLine: false,
          allowSpaces: false,
          items: ({ query }: { query: string }) => filterSlashCommands(query),
          command: ({
            editor,
            range,
            props,
          }: {
            editor: Editor
            range: Range
            props: SlashCommandItem
          }) => {
            props.command({ editor, range })
          },
          render: () => {
            let reactRenderer: ReactRenderer | null = null
            let unmountPopup: (() => void) | null = null

            return {
              onStart: (props: SuggestionProps<SlashCommandItem, SlashCommandItem>) => {
                reactRenderer = new ReactRenderer(SlashCommandList, {
                  props,
                  editor: props.editor,
                })
                unmountPopup = props.mount(reactRenderer.element)
              },
              onUpdate: (props: SuggestionProps<SlashCommandItem, SlashCommandItem>) => {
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
