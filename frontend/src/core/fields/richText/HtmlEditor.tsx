import Placeholder from '@tiptap/extension-placeholder'
import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import type { Extensions } from '@tiptap/core'
import { useEffect, useMemo } from 'react'
import { HtmlEditorBubbleMenu } from './HtmlEditorBubbleMenu'
import { createHtmlSlashCommandsExtension } from './htmlSlashCommands'

export interface HtmlEditorProps {
  value: string
  onChange: (value: string) => void
  className?: string
  placeholder?: string
  extensions?: Extensions
}

const DEFAULT_PLACEHOLDER = "Type '/' for commands…"

export function HtmlEditor({
  value,
  onChange,
  className,
  placeholder = DEFAULT_PLACEHOLDER,
  extensions: extraExtensions,
}: HtmlEditorProps) {
  const extensions = useMemo(
    () => [
      StarterKit.configure({
        link: {
          openOnClick: false,
          autolink: true,
          defaultProtocol: 'https',
          HTMLAttributes: {
            rel: 'noopener noreferrer',
            target: '_blank',
          },
        },
        underline: {},
      }),
      Placeholder.configure({
        placeholder,
      }),
      createHtmlSlashCommandsExtension(),
      ...(extraExtensions ?? []),
    ],
    [extraExtensions, placeholder],
  )

  const editor = useEditor({
    immediatelyRender: true,
    extensions,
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

  const rootClassName = ['field-html-editor', className].filter(Boolean).join(' ')

  if (!editor) {
    return <div className={rootClassName} />
  }

  return (
    <div className={rootClassName}>
      <HtmlEditorBubbleMenu editor={editor} />
      <EditorContent editor={editor} className="field-html-editor__content" />
    </div>
  )
}
