import { HtmlEditor, MarkdownDisplay } from '@/core/fields/richText'
import { useCallback, useEffect, useRef, useState } from 'react'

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

interface DocumentMarkdownEditorProps {
  value: string
  onChange: (value: string) => void
  showPreview: boolean
}

function DocumentMarkdownEditor({ value, onChange, showPreview }: DocumentMarkdownEditorProps) {
  return (
    <div className="document-editor__markdown">
      <AutoGrowTextarea
        className="field-input document-editor__markdown-source"
        value={value}
        onChange={onChange}
        placeholder="Start writing markdown…"
      />
      {showPreview ? (
        <MarkdownDisplay markdown={value} className="document-editor__markdown-preview field-markdown" />
      ) : null}
    </div>
  )
}

export interface DocumentContentEditorProps {
  contentType: unknown
  value: unknown
  onChange: (value: unknown) => void
  showMarkdownPreview?: boolean
}

export function DocumentContentEditor({
  contentType,
  value,
  onChange,
  showMarkdownPreview = false,
}: DocumentContentEditorProps) {
  const stringValue = value == null ? '' : String(value)

  if (contentType === 'html') {
    return (
      <HtmlEditor
        className="field-html-editor--canvas"
        value={stringValue}
        onChange={onChange}
      />
    )
  }

  if (contentType === 'markdown') {
    return (
      <DocumentMarkdownEditor
        value={stringValue}
        onChange={onChange}
        showPreview={showMarkdownPreview}
      />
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
