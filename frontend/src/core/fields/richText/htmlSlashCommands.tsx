import type { Editor, Range } from '@tiptap/core'
import { Extension } from '@tiptap/core'
import { PluginKey } from '@tiptap/pm/state'
import { ReactRenderer } from '@tiptap/react'
import Suggestion, { type SuggestionProps } from '@tiptap/suggestion'
import { filterSlashCommandMenuItems } from './slashCommandExecutors'
import { SlashCommandList, type SlashCommandListRef } from './SlashCommandList'
import type { HtmlSlashCommandItem } from './slashCommandTypes'

export { SlashCommandList, type SlashCommandListRef } from './SlashCommandList'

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
