import TaskItem from '@tiptap/extension-task-item'
import TaskList from '@tiptap/extension-task-list'
import type { Extensions } from '@tiptap/core'
import { registerSlashCommands } from '../fields/richText/htmlSlashCommands'
import { wikilinkHtml } from '../utils/wikilinks'

registerSlashCommands([
  {
    title: 'To-do list',
    description: 'Track tasks with checkboxes',
    keywords: ['todo', 'task', 'checkbox'],
    command: ({ editor, range }) => {
      editor
        .chain()
        .focus()
        .deleteRange(range)
        .insertContent(
          '<ul data-type="taskList"><li data-type="taskItem" data-checked="false"><p>Task</p></li></ul>',
        )
        .run()
    },
  },
  {
    title: 'Toggle',
    description: 'Collapsible content block',
    keywords: ['collapse', 'details'],
    command: ({ editor, range }) => {
      editor
        .chain()
        .focus()
        .deleteRange(range)
        .insertContent(
          '<details class="workspace-toggle"><summary>Toggle</summary><p>Hidden content</p></details>',
        )
        .run()
    },
  },
  {
    title: 'Callout',
    description: 'Highlighted info block',
    keywords: ['info', 'warning', 'tip', 'note'],
    command: ({ editor, range }) => {
      editor
        .chain()
        .focus()
        .deleteRange(range)
        .insertContent(
          '<div class="workspace-callout workspace-callout--info" data-callout="info"><p>Callout text</p></div>',
        )
        .run()
    },
  },
  {
    title: 'Page link',
    description: 'Insert a wikilink to another page',
    keywords: ['wikilink', 'internal', 'page'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).insertContent(wikilinkHtml('Page name')).run()
    },
  },
  {
    title: 'Inline database',
    description: 'Embed a database view in this page',
    keywords: ['database', 'table', 'kanban', 'embed'],
    command: ({ editor, range }) => {
      editor.chain().focus().deleteRange(range).run()
      window.dispatchEvent(
        new CustomEvent('workspace:open-embedded-database-modal', {
          detail: { editor },
        }),
      )
    },
  },
])

export const workspaceEditorExtensions: Extensions = [
  TaskList.configure({ HTMLAttributes: { class: 'workspace-task-list' } }),
  TaskItem.configure({ nested: true, HTMLAttributes: { class: 'workspace-task-item' } }),
]

export const WORKSPACE_EMBEDDED_DATABASE_EVENT = 'workspace:open-embedded-database-modal'
