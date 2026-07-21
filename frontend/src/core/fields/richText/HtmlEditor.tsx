import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import { useEffect } from 'react'
import { HtmlEditorToolbar } from './HtmlEditorToolbar'

export interface HtmlEditorProps {
  value: string
  onChange: (value: string) => void
  className?: string
}

export function HtmlEditor({ value, onChange, className }: HtmlEditorProps) {
  const editor = useEditor({
    immediatelyRender: true,
    extensions: [
      StarterKit.configure({
        link: {
          openOnClick: false,
          HTMLAttributes: {
            rel: 'noopener noreferrer',
          },
        },
      }),
    ],
    content: value,
    onUpdate: ({ editor: currentEditor }) => {
      onChange(currentEditor.getHTML())
    },
  })

  useEffect(() => {
    if (!editor) {
      return
    }

    const current = editor.getHTML()
    if (value !== current) {
      editor.commands.setContent(value, { emitUpdate: false })
    }
  }, [editor, value])

  return (
    <div className={className ?? 'field-html-editor'}>
      <HtmlEditorToolbar editor={editor} />
      <EditorContent editor={editor} />
    </div>
  )
}
