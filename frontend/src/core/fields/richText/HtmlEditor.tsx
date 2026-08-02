import Placeholder from '@tiptap/extension-placeholder'
import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import type { Extensions } from '@tiptap/core'
import { useEffect, useMemo } from 'react'
import { replacePlainWikilinksInHtml } from '../../utils/wikilinks'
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
    content: replacePlainWikilinksInHtml(value),
    onUpdate: ({ editor: currentEditor }) => {
      onChange(replacePlainWikilinksInHtml(currentEditor.getHTML()))
    },
  })

  useEffect(() => {
    if (!editor) {
      return
    }

    const normalized = replacePlainWikilinksInHtml(value)
    const current = editor.getHTML()
    if (normalized !== current) {
      editor.commands.setContent(normalized, { emitUpdate: false })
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
