import type { FieldSnippetProps } from './types'
import { MarkdownDisplay } from './richText/MarkdownDisplay'
import { MarkdownEditor } from './richText/MarkdownEditor'
import { markdownPreview } from './richText/plainTextPreview'

function formatScalar(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  return String(value)
}

export function MarkdownField({ value, mode, onChange }: FieldSnippetProps) {
  const markdown = formatScalar(value)

  if (mode === 'edit') {
    if (!onChange) {
      if (!markdown) {
        return <span className="field-empty">—</span>
      }
      return <MarkdownDisplay markdown={markdown} className="field-markdown" />
    }

    return <MarkdownEditor value={markdown} onChange={(next) => onChange(next)} />
  }

  if (mode === 'list') {
    if (!markdown) {
      return <span className="field-empty">—</span>
    }
    return <span className="field-markdown-preview">{markdownPreview(markdown)}</span>
  }

  if (!markdown) {
    return <span className="field-empty">—</span>
  }

  return <MarkdownDisplay markdown={markdown} className="field-markdown" />
}
