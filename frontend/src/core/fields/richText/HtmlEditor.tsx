import Placeholder from '@tiptap/extension-placeholder'
import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import type { Extensions } from '@tiptap/core'
import { useEffect, useMemo, useRef } from 'react'
import { replacePlainWikilinksInHtml } from '../../utils/wikilinks'
import { HtmlEditorBubbleMenu } from './HtmlEditorBubbleMenu'
import { createHtmlSlashCommandsExtension } from './htmlSlashCommands'
import type { HtmlSlashCommandItem } from './slashCommandTypes'

export interface HtmlEditorProps {
  value: string
  onChange: (value: string) => void
  className?: string
  placeholder?: string
  extensions?: Extensions
  slashCommands?: readonly HtmlSlashCommandItem[]
  enableWikilinks?: boolean
  editable?: boolean
}

const DEFAULT_PLACEHOLDER = "Type '/' for commands…"

export function HtmlEditor({
  value,
  onChange,
  className,
  placeholder = DEFAULT_PLACEHOLDER,
  extensions: extraExtensions,
  slashCommands = [],
  enableWikilinks = false,
  editable = true,
}: HtmlEditorProps) {
  const slashCommandsRef = useRef(slashCommands)
  slashCommandsRef.current = slashCommands

  const normalizeHtml = (html: string) =>
    enableWikilinks ? replacePlainWikilinksInHtml(html) : html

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
      createHtmlSlashCommandsExtension(() => slashCommandsRef.current),
      ...(extraExtensions ?? []),
    ],
    [extraExtensions, placeholder],
  )

  const editor = useEditor({
    immediatelyRender: true,
    extensions,
    content: normalizeHtml(value),
    editable,
    onUpdate: ({ editor: currentEditor }) => {
      onChange(normalizeHtml(currentEditor.getHTML()))
    },
  })

  useEffect(() => {
    if (!editor) {
      return
    }
    editor.setEditable(editable)
  }, [editable, editor])

  useEffect(() => {
    if (!editor) {
      return
    }

    const normalized = normalizeHtml(value)
    const current = editor.getHTML()
    if (normalized !== current) {
      editor.commands.setContent(normalized, { emitUpdate: false })
    }
  }, [editor, value, enableWikilinks])

  const rootClassName = ['field-html-editor', className].filter(Boolean).join(' ')

  if (!editor) {
    return <div className={rootClassName} />
  }

  return (
    <div className={rootClassName}>
      {editable ? <HtmlEditorBubbleMenu editor={editor} /> : null}
      <EditorContent editor={editor} className="field-html-editor__content" />
    </div>
  )
}
