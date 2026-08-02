import type { Editor, Range } from '@tiptap/core'
import { Extension, InputRule, Mark, mergeAttributes } from '@tiptap/core'
import { Plugin, PluginKey } from '@tiptap/pm/state'
import { ReactRenderer } from '@tiptap/react'
import Suggestion, { type SuggestionProps } from '@tiptap/suggestion'
import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from 'react'
import { pageMentionHtml, replacePlainWikilinksInHtml, wikilinkHtml } from '../../utils/wikilinks'
import type { SlashCommandListRef } from './SlashCommandList'

export interface WikilinkPageOption {
  id: number | string
  name: string
  icon?: string | null
}

export interface WikilinkExtensionOptions {
  pages?: WikilinkPageOption[]
  onPageSelect?: (page: WikilinkPageOption) => void
}

interface SuggestionItem {
  id: string
  label: string
  pageName: string
  kind: 'wikilink' | 'mention'
}

interface SuggestionListRef {
  onKeyDown: (event: KeyboardEvent) => boolean
}

type SuggestionListProps = Pick<SuggestionProps<SuggestionItem, SuggestionItem>, 'items' | 'command'>

const WikilinkSuggestionList = forwardRef<SuggestionListRef, SuggestionListProps>(
  function WikilinkSuggestionList({ items, command }, ref) {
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
          <p className="html-slash-menu__empty">No pages found</p>
        </div>
      )
    }

    return (
      <div className="html-slash-menu" role="listbox">
        {items.map((item, index) => (
          <button
            key={item.id}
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
            <span className="html-slash-menu__title">{item.label}</span>
            <span className="html-slash-menu__description">
              {item.kind === 'mention' ? 'Page mention' : 'Wikilink'}
            </span>
          </button>
        ))}
      </div>
    )
  },
)

function filterPages(pages: WikilinkPageOption[], query: string): WikilinkPageOption[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    return pages.slice(0, 12)
  }
  return pages
    .filter((page) => page.name.toLowerCase().includes(normalized))
    .slice(0, 12)
}

export const WikilinkMark = Mark.create({
  name: 'wikilink',

  addAttributes() {
    return {
      'data-wikilink': {
        default: null,
        parseHTML: (element) => element.getAttribute('data-wikilink'),
        renderHTML: (attributes) => ({
          'data-wikilink': attributes['data-wikilink'],
        }),
      },
    }
  },

  parseHTML() {
    return [{ tag: 'a[data-wikilink]' }, { tag: 'span[data-wikilink]' }]
  },

  renderHTML({ HTMLAttributes }) {
    return ['a', mergeAttributes(HTMLAttributes, { href: '#' }), 0]
  },

  addInputRules() {
    return [
      new InputRule({
        find: /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]$/,
        handler: ({ range, match, chain }) => {
          const pageName = match[1]?.trim()
          if (!pageName) {
            return null
          }
          const alias = match[2]?.trim()
          chain()
            .deleteRange(range)
            .insertContent(wikilinkHtml(pageName, alias))
            .run()
        },
      }),
    ]
  },
})

export const PageMentionMark = Mark.create({
  name: 'pageMention',

  addAttributes() {
    return {
      'data-page-mention': {
        default: null,
        parseHTML: (element) => element.getAttribute('data-page-mention'),
        renderHTML: (attributes) => ({
          'data-page-mention': attributes['data-page-mention'],
        }),
      },
    }
  },

  parseHTML() {
    return [{ tag: 'span[data-page-mention]' }]
  },

  renderHTML({ HTMLAttributes }) {
    return ['span', mergeAttributes(HTMLAttributes, { class: 'page-mention' }), 0]
  },

  addInputRules() {
    return [
      new InputRule({
        find: /@([^\s@]+)$/,
        handler: ({ range, match, chain }) => {
          const pageName = match[1]?.trim()
          if (!pageName) {
            return null
          }
          chain()
            .deleteRange(range)
            .insertContent(pageMentionHtml(pageName))
            .run()
        },
      }),
    ]
  },
})

function createWikilinkSuggestionExtension(
  name: string,
  char: string,
  kind: 'wikilink' | 'mention',
  getPages: () => WikilinkPageOption[],
  insertContent: (pageName: string) => string,
) {
  return Extension.create({
    name,
    addProseMirrorPlugins() {
      return [
        Suggestion<SuggestionItem, SuggestionItem>({
          pluginKey: new PluginKey(`${name}Suggestion`),
          editor: this.editor,
          char,
          startOfLine: false,
          allowSpaces: kind === 'wikilink',
          items: ({ query }: { query: string }) =>
            filterPages(getPages(), query).map((page) => ({
              id: `${kind}-${page.id}`,
              label: page.icon ? `${page.icon} ${page.name}` : page.name,
              pageName: page.name,
              kind,
            })),
          command: ({
            editor,
            range,
            props,
          }: {
            editor: Editor
            range: Range
            props: SuggestionItem
          }) => {
            editor
              .chain()
              .focus()
              .deleteRange(range)
              .insertContent(insertContent(props.pageName))
              .run()
          },
          render: () => {
            let reactRenderer: ReactRenderer | null = null
            let unmountPopup: (() => void) | null = null

            return {
              onStart: (props: SuggestionProps<SuggestionItem, SuggestionItem>) => {
                reactRenderer = new ReactRenderer(WikilinkSuggestionList, {
                  props,
                  editor: props.editor,
                })
                unmountPopup = props.mount(reactRenderer.element)
              },
              onUpdate: (props: SuggestionProps<SuggestionItem, SuggestionItem>) => {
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

export function createWikilinkExtensions(options: WikilinkExtensionOptions = {}) {
  const getPages = () => options.pages ?? []

  const normalizer = Extension.create({
    name: 'wikilinkNormalizer',
    onCreate() {
      const html = this.editor.getHTML()
      const normalized = replacePlainWikilinksInHtml(html)
      if (normalized !== html) {
        this.editor.commands.setContent(normalized, { emitUpdate: true })
      }
    },
  })

  const clickHandler = Extension.create({
    name: 'wikilinkClickHandler',
    addProseMirrorPlugins() {
      return [
        new Plugin({
          props: {
            handleClick: (_view, _pos, event) => {
              const target = event.target
              if (!(target instanceof Element)) {
                return false
              }

              const wikilinkElement = target.closest('[data-wikilink]')
              if (wikilinkElement) {
                event.preventDefault()
                const pageName = wikilinkElement.getAttribute('data-wikilink')?.trim()
                if (!pageName) {
                  return true
                }
                const page = getPages().find(
                  (item) => item.name.trim().toLowerCase() === pageName.toLowerCase(),
                )
                if (page) {
                  options.onPageSelect?.(page)
                }
                return true
              }

              const mentionElement = target.closest('[data-page-mention]')
              if (mentionElement) {
                event.preventDefault()
                const pageName = mentionElement.getAttribute('data-page-mention')?.trim()
                if (!pageName) {
                  return true
                }
                const page = getPages().find(
                  (item) => item.name.trim().toLowerCase() === pageName.toLowerCase(),
                )
                if (page) {
                  options.onPageSelect?.(page)
                }
                return true
              }

              return false
            },
          },
        }),
      ]
    },
  })

  return [
    WikilinkMark,
    PageMentionMark,
    normalizer,
    clickHandler,
    createWikilinkSuggestionExtension(
      'wikilinkSuggestions',
      '[[',
      'wikilink',
      getPages,
      (pageName) => wikilinkHtml(pageName),
    ),
    createWikilinkSuggestionExtension(
      'pageMentionSuggestions',
      '@',
      'mention',
      getPages,
      (pageName) => pageMentionHtml(pageName),
    ),
  ]
}
