import { useCallback, useEffect, useRef, useState } from 'react'
import { HtmlEditor, MarkdownEditor } from '@/core/fields/richText'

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

function measureTextHeight(text: string, minHeight: number, extra = 0): number {
  if (typeof document === 'undefined') {
    return minHeight
  }

  const probe = document.createElement('textarea')
  probe.value = text
  probe.rows = 1
  probe.style.position = 'absolute'
  probe.style.visibility = 'hidden'
  probe.style.pointerEvents = 'none'
  probe.style.height = '0'
  probe.style.width = '720px'
  probe.style.border = '0'
  probe.style.padding = '0'
  probe.style.fontSize = '1.125rem'
  probe.style.lineHeight = '1.75'
  probe.style.boxSizing = 'border-box'
  document.body.appendChild(probe)
  const measured = probe.scrollHeight + extra
  document.body.removeChild(probe)
  return Math.max(minHeight, measured)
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
}

function DocumentMarkdownEditor({ value, onChange }: DocumentMarkdownEditorProps) {
  const minHeight = useViewportEditorMinHeight(180)
  const height = measureTextHeight(value, minHeight, 96)

  return (
    <MarkdownEditor
      className="document-editor__markdown"
      value={value}
      onChange={onChange}
      height={height}
    />
  )
}

export interface DocumentContentEditorProps {
  contentType: unknown
  value: unknown
  onChange: (value: unknown) => void
}

export function DocumentContentEditor({
  contentType,
  value,
  onChange,
}: DocumentContentEditorProps) {
  const stringValue = value == null ? '' : String(value)

  if (contentType === 'html') {
    return (
      <HtmlEditor
        className="field-html-editor document-editor__html"
        value={stringValue}
        onChange={onChange}
      />
    )
  }

  if (contentType === 'markdown') {
    return <DocumentMarkdownEditor value={stringValue} onChange={onChange} />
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
