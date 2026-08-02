import { HtmlEditor, MarkdownDisplay, useSlashCommands } from '../../fields/richText'
import { MarkdownWikilinkTextarea } from '../../fields/richText/MarkdownWikilinkTextarea'
import type { WikilinkPageOption } from '../../fields/richText/WikilinkExtension'
import { useCallback, useEffect, useRef, useState } from 'react'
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

interface AutoGrowTextareaProps {
  value: string
  onChange: (value: string) => void
  className?: string
  placeholder?: string
}

function AutoGrowTextarea({
  value,
  onChange,
  className,
  placeholder,
}: AutoGrowTextareaProps) {
  const ref = useRef<HTMLTextAreaElement>(null)
  const minHeight = useViewportEditorMinHeight()

  const resize = useCallback(() => {
    const element = ref.current
    if (!element) {
      return
    }
    element.style.height = '0'
    element.style.height = `${Math.max(minHeight, element.scrollHeight)}px`
  }, [minHeight])

  useEffect(() => {
    resize()
  }, [resize, value])

  useEffect(() => {
    window.addEventListener('resize', resize)
    return () => window.removeEventListener('resize', resize)
  }, [resize])

  return (
    <textarea
      ref={ref}
      className={className}
      value={value}
      placeholder={placeholder}
      rows={1}
      onChange={(event) => {
        onChange(event.target.value)
        requestAnimationFrame(resize)
      }}
    />
  )
}

export interface DocumentContentEditorProps {
  contentType: unknown
  value: unknown
  onChange: (value: unknown) => void
  showMarkdownPreview?: boolean
  htmlEditorExtensions?: Extensions
  htmlEditorPlaceholder?: string
  wikiPageOptions?: WikilinkPageOption[]
  onPageSelect?: (pageId: number) => void
}

export function DocumentContentEditor({
  contentType,
  value,
  onChange,
  showMarkdownPreview = false,
  htmlEditorExtensions,
  htmlEditorPlaceholder,
  wikiPageOptions,
  onPageSelect,
}: DocumentContentEditorProps) {
  const stringValue = value == null ? '' : String(value)
  const minHeight = useViewportEditorMinHeight()
  const { commands: htmlSlashCommands } = useSlashCommands('html')

  if (contentType === 'html') {
    return (
      <HtmlEditor
        className="field-html-editor--canvas"
        value={stringValue}
        onChange={onChange}
        extensions={htmlEditorExtensions}
        placeholder={htmlEditorPlaceholder}
        slashCommands={htmlSlashCommands}
      />
    )
  }

  if (contentType === 'markdown') {
    const textarea =
      wikiPageOptions && wikiPageOptions.length > 0 ? (
        <MarkdownWikilinkTextarea
          className="field-input document-editor__markdown-source"
          value={stringValue}
          onChange={onChange}
          pages={wikiPageOptions}
          onPageSelect={onPageSelect}
          placeholder="Start writing markdown… Type [[ for page links. Ctrl+click a link to open it."
          minHeight={minHeight}
        />
      ) : (
        <AutoGrowTextarea
          className="field-input document-editor__markdown-source"
          value={stringValue}
          onChange={onChange}
          placeholder="Start writing markdown…"
        />
      )

    return (
      <div className="document-editor__markdown">
        {textarea}
        {showMarkdownPreview ? (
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
    <AutoGrowTextarea
      className="field-input document-editor__text"
      value={stringValue}
      onChange={onChange}
      placeholder="Start writing…"
    />
  )
}
