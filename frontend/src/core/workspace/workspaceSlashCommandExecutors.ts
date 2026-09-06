import { registerSlashCommandExecutor } from '@/core/fields/richText/slashCommandExecutors'
import { WORKSPACE_EMBEDDED_DATABASE_EVENT } from './workspaceEditorExtensions'

registerSlashCommandExecutor('embedded_database', {
  html: ({ editor, range }) => {
    editor.chain().focus().deleteRange(range).run()
    window.dispatchEvent(
      new CustomEvent(WORKSPACE_EMBEDDED_DATABASE_EVENT, {
        detail: { editor },
      }),
    )
  },
})
