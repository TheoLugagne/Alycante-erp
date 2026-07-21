import type { Editor } from '@tiptap/core'
import { useEditorState } from '@tiptap/react'

export interface HtmlEditorToolbarProps {
  editor: Editor | null
}

interface ToolbarButtonProps {
  label: string
  title: string
  active?: boolean
  disabled?: boolean
  onClick: () => void
}

function ToolbarButton({ label, title, active, disabled, onClick }: ToolbarButtonProps) {
  return (
    <button
      type="button"
      className={[
        'field-html-editor__toolbar-btn',
        active && 'field-html-editor__toolbar-btn--active',
      ]
        .filter(Boolean)
        .join(' ')}
      aria-label={title}
      title={title}
      disabled={disabled}
      onClick={onClick}
    >
      {label}
    </button>
  )
}

function ToolbarDivider() {
  return <span className="field-html-editor__toolbar-divider" aria-hidden="true" />
}

export function HtmlEditorToolbar({ editor }: HtmlEditorToolbarProps) {
  const state = useEditorState({
    editor,
    selector: ({ editor: currentEditor }) => {
      if (!currentEditor) {
        return null
      }

      return {
        editable: currentEditor.isEditable,
        canUndo: currentEditor.can().undo(),
        canRedo: currentEditor.can().redo(),
        isBold: currentEditor.isActive('bold'),
        isItalic: currentEditor.isActive('italic'),
        isStrike: currentEditor.isActive('strike'),
        isH1: currentEditor.isActive('heading', { level: 1 }),
        isH2: currentEditor.isActive('heading', { level: 2 }),
        isH3: currentEditor.isActive('heading', { level: 3 }),
        isBulletList: currentEditor.isActive('bulletList'),
        isOrderedList: currentEditor.isActive('orderedList'),
        isBlockquote: currentEditor.isActive('blockquote'),
        isCodeBlock: currentEditor.isActive('codeBlock'),
        isLink: currentEditor.isActive('link'),
      }
    },
  })

  if (!editor || !state) {
    return null
  }

  const setLink = () => {
    const previousUrl = editor.getAttributes('link').href as string | undefined
    const url = window.prompt('Link URL', previousUrl ?? '')

    if (url === null) {
      return
    }

    if (url === '') {
      editor.chain().focus().extendMarkRange('link').unsetLink().run()
      return
    }

    editor.chain().focus().extendMarkRange('link').setLink({ href: url }).run()
  }

  return (
    <div className="field-html-editor__toolbar" role="toolbar" aria-label="HTML formatting">
      <ToolbarButton
        label="B"
        title="Bold"
        active={state.isBold}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleBold().run()}
      />
      <ToolbarButton
        label="I"
        title="Italic"
        active={state.isItalic}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleItalic().run()}
      />
      <ToolbarButton
        label="S"
        title="Strikethrough"
        active={state.isStrike}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleStrike().run()}
      />
      <ToolbarDivider />
      <ToolbarButton
        label="H1"
        title="Heading 1"
        active={state.isH1}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleHeading({ level: 1 }).run()}
      />
      <ToolbarButton
        label="H2"
        title="Heading 2"
        active={state.isH2}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}
      />
      <ToolbarButton
        label="H3"
        title="Heading 3"
        active={state.isH3}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}
      />
      <ToolbarDivider />
      <ToolbarButton
        label="• List"
        title="Bullet list"
        active={state.isBulletList}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleBulletList().run()}
      />
      <ToolbarButton
        label="1. List"
        title="Ordered list"
        active={state.isOrderedList}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleOrderedList().run()}
      />
      <ToolbarDivider />
      <ToolbarButton
        label="Quote"
        title="Blockquote"
        active={state.isBlockquote}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleBlockquote().run()}
      />
      <ToolbarButton
        label="Code"
        title="Code block"
        active={state.isCodeBlock}
        disabled={!state.editable}
        onClick={() => editor.chain().focus().toggleCodeBlock().run()}
      />
      <ToolbarButton
        label="Link"
        title="Insert link"
        active={state.isLink}
        disabled={!state.editable}
        onClick={setLink}
      />
      <ToolbarDivider />
      <ToolbarButton
        label="Undo"
        title="Undo"
        disabled={!state.editable || !state.canUndo}
        onClick={() => editor.chain().focus().undo().run()}
      />
      <ToolbarButton
        label="Redo"
        title="Redo"
        disabled={!state.editable || !state.canRedo}
        onClick={() => editor.chain().focus().redo().run()}
      />
    </div>
  )
}
