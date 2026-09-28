import { LazyHtmlEditor } from '../../fields/richText/LazyHtmlEditor'
import { MarkdownDisplay } from '../../fields/richText/MarkdownDisplay'
import { MarkdownWikilinkTextarea } from '../../fields/richText/MarkdownWikilinkTextarea'
import { SlashCommandTextarea } from '../../fields/richText/SlashCommandTextarea'
import { useSlashCommands } from '../../fields/richText/useSlashCommands'
import type { WikilinkPageOption } from '../../fields/richText/WikilinkExtension'
import { useEffect, useState } from 'react'
import type { Extensions } from '@tiptap/core'

function useViewportEditorMinHeight(offset = 160): number {
  const [minHeight, setMinHeight] = useState(480)

  useEffect(() => {
    const update = () => {
      setMinHeight(Math.max(480, window.innerHeight - offset))
    }
    update()
    window.addEventListener('resize', update)
    return () => window.removeEventListener('resize', update)
  }, [offset])

  return minHeight
}

export type MarkdownViewMode = 'write' | 'preview' | 'split'

export interface DocumentContentEditorProps {
  contentType: unknown
  value: unknown
  onChange: (value: unknown) => void
  markdownView?: MarkdownViewMode
  htmlEditorExtensions?: Extensions
  htmlEditorPlaceholder?: string
  wikiPageOptions?: WikilinkPageOption[]
  onPageSelect?: (pageId: number) => void
  readOnly?: boolean
}

export function DocumentContentEditor({
  contentType,
  value,
  onChange,
  markdownView = 'write',
  htmlEditorExtensions,
  htmlEditorPlaceholder,
  wikiPageOptions,
  onPageSelect,
  readOnly = false,
}: DocumentContentEditorProps) {
  const stringValue = value == null ? '' : String(value)
  const minHeight = useViewportEditorMinHeight()
  const hasWikiPages = Boolean(wikiPageOptions && wikiPageOptions.length > 0)
  const editorScope = hasWikiPages ? 'workspace' : 'document'
  const { commands: htmlSlashCommands } = useSlashCommands('html', editorScope)
  const { commands: markdownSlashCommands } = useSlashCommands('markdown', editorScope)
  const { commands: textSlashCommands } = useSlashCommands('text', editorScope)

  if (contentType === 'html') {
    return (
      <LazyHtmlEditor
        className="field-html-editor--canvas"
        value={stringValue}
        onChange={onChange}
        extensions={htmlEditorExtensions}
        placeholder={htmlEditorPlaceholder}
        slashCommands={readOnly ? [] : htmlSlashCommands}
        enableWikilinks={hasWikiPages}
        editable={!readOnly}
      />
    )
  }

  if (contentType === 'markdown') {
    const markdownPlaceholder = hasWikiPages
      ? 'Start writing markdown… Type / for commands, [[ for page links. Ctrl+click a link to open it.'
      : 'Start writing markdown… Type / for commands.'
    const textarea =
      hasWikiPages ? (
        <MarkdownWikilinkTextarea
          className="field-input document-editor__markdown-source"
          value={stringValue}
          onChange={onChange}
          pages={wikiPageOptions}
          onPageSelect={onPageSelect}
          slashCommands={readOnly ? [] : markdownSlashCommands}
          placeholder={markdownPlaceholder}
          minHeight={minHeight}
          readOnly={readOnly}
        />
      ) : (
        <SlashCommandTextarea
          className="field-input document-editor__markdown-source"
          value={stringValue}
          onChange={onChange}
          slashCommands={readOnly ? [] : markdownSlashCommands}
          placeholder={markdownPlaceholder}
          minHeight={minHeight}
          readOnly={readOnly}
        />
      )

    const showPreview = markdownView !== 'write'

    return (
      <div className={`document-editor__markdown document-editor__markdown--${markdownView}`}>
        {textarea}
        {showPreview ? (
          <MarkdownDisplay
            markdown={stringValue}
            className="document-editor__markdown-preview field-markdown"
            pages={wikiPageOptions}
            onPageSelect={onPageSelect}
          />
        ) : null}
      </div>
    )
  }

  return (
    <SlashCommandTextarea
      className="field-input document-editor__text"
      value={stringValue}
      onChange={onChange}
      slashCommands={readOnly ? [] : textSlashCommands}
      placeholder="Start writing… Type / for commands."
      minHeight={minHeight}
      readOnly={readOnly}
    />
  )
}
