import type { Editor } from '@tiptap/core'
import { BubbleMenu } from '@tiptap/react/menus'
import type { MouseEvent } from 'react'
import { applyLinkToSelection } from './editorLinkUtils'

function BubbleToolbarButton({
  label,
  title,
  active,
  disabled,
  onClick,
}: {
  label: string
  title: string
  active?: boolean
  disabled?: boolean
  onClick: () => void
}) {
  const keepSelection = (event: MouseEvent<HTMLButtonElement>) => {
    event.preventDefault()
  }

  return (
    <button
      type="button"
      className={
        active
          ? 'html-bubble-menu__btn html-bubble-menu__btn--active'
          : 'html-bubble-menu__btn'
      }
      aria-label={title}
      title={title}
      disabled={disabled}
      onMouseDown={keepSelection}
      onClick={onClick}
    >
      {label}
    </button>
  )
}

export interface HtmlEditorBubbleMenuProps {
  editor: Editor
}

export function HtmlEditorBubbleMenu({ editor }: HtmlEditorBubbleMenuProps) {
  return (
    <BubbleMenu editor={editor} className="html-bubble-menu">
      <BubbleToolbarButton
        label="B"
        title="Bold"
        active={editor.isActive('bold')}
        onClick={() => editor.chain().focus().toggleBold().run()}
      />
      <BubbleToolbarButton
        label="I"
        title="Italic"
        active={editor.isActive('italic')}
        onClick={() => editor.chain().focus().toggleItalic().run()}
      />
      <BubbleToolbarButton
        label="U"
        title="Underline"
        active={editor.isActive('underline')}
        onClick={() => editor.chain().focus().toggleUnderline().run()}
      />
      <BubbleToolbarButton
        label="S"
        title="Strikethrough"
        active={editor.isActive('strike')}
        onClick={() => editor.chain().focus().toggleStrike().run()}
      />
      <BubbleToolbarButton
        label="Code"
        title="Inline code"
        active={editor.isActive('code')}
        onClick={() => editor.chain().focus().toggleCode().run()}
      />
      <span className="html-bubble-menu__divider" aria-hidden="true" />
      <BubbleToolbarButton
        label="H1"
        title="Heading 1"
        active={editor.isActive('heading', { level: 1 })}
        onClick={() => editor.chain().focus().toggleHeading({ level: 1 }).run()}
      />
      <BubbleToolbarButton
        label="H2"
        title="Heading 2"
        active={editor.isActive('heading', { level: 2 })}
        onClick={() => editor.chain().focus().toggleHeading({ level: 2 }).run()}
      />
      <BubbleToolbarButton
        label="H3"
        title="Heading 3"
        active={editor.isActive('heading', { level: 3 })}
        onClick={() => editor.chain().focus().toggleHeading({ level: 3 }).run()}
      />
      <span className="html-bubble-menu__divider" aria-hidden="true" />
      <BubbleToolbarButton
        label="• List"
        title="Bullet list"
        active={editor.isActive('bulletList')}
        onClick={() => editor.chain().focus().toggleBulletList().run()}
      />
      <BubbleToolbarButton
        label="1. List"
        title="Numbered list"
        active={editor.isActive('orderedList')}
        onClick={() => editor.chain().focus().toggleOrderedList().run()}
      />
      <BubbleToolbarButton
        label="Quote"
        title="Blockquote"
        active={editor.isActive('blockquote')}
        onClick={() => editor.chain().focus().toggleBlockquote().run()}
      />
      <span className="html-bubble-menu__divider" aria-hidden="true" />
      <BubbleToolbarButton
        label="Link"
        title="Insert link"
        active={editor.isActive('link')}
        onClick={() => applyLinkToSelection(editor)}
      />
      <BubbleToolbarButton
        label="Unlink"
        title="Remove link"
        disabled={!editor.isActive('link')}
        onClick={() => editor.chain().focus().extendMarkRange('link').unsetLink().run()}
      />
    </BubbleMenu>
  )
}
