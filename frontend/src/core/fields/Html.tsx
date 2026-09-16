import type { FieldSnippetProps } from './types'
import { HtmlDisplay } from './richText/HtmlDisplay'
import { LazyHtmlEditor } from './richText/LazyHtmlEditor'
import { htmlPreview } from './richText/plainTextPreview'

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

    return <LazyHtmlEditor value={html} onChange={(next) => onChange(next)} />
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
