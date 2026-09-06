import TaskItem from '@tiptap/extension-task-item'
import TaskList from '@tiptap/extension-task-list'
import type { Extensions } from '@tiptap/core'

export const workspaceEditorExtensions: Extensions = [
  TaskList.configure({ HTMLAttributes: { class: 'workspace-task-list' } }),
  TaskItem.configure({ nested: true, HTMLAttributes: { class: 'workspace-task-item' } }),
]

import './workspaceSlashCommandExecutors'

export const WORKSPACE_EMBEDDED_DATABASE_EVENT = 'workspace:open-embedded-database-modal'
