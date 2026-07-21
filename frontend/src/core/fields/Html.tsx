import type { FieldSnippetProps } from './types'
import { HtmlDisplay, HtmlEditor, htmlPreview } from './richText'

function formatScalar(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  return String(value)
}

export function HtmlField({ value, mode, onChange }: FieldSnippetProps) {
  const html = formatScalar(value)

  if (mode === 'edit') {
    if (!onChange) {
      if (!html) {
        return <span className="field-empty">—</span>
      }
      return <HtmlDisplay html={html} className="field-html" />
    }

    return <HtmlEditor value={html} onChange={(next) => onChange(next)} />
  }

  if (mode === 'list') {
    if (!html) {
      return <span className="field-empty">—</span>
    }
    return <span className="field-html-preview">{htmlPreview(html)}</span>
  }

  if (!html) {
    return <span className="field-empty">—</span>
  }

  return <HtmlDisplay html={html} className="field-html" />
}
