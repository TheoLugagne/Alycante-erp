import type { FieldSnippetProps } from './types'

function formatDate(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  const text = String(value)
  if (/^\d{4}-\d{2}-\d{2}/.test(text)) {
    return text.slice(0, 10)
  }
  return text
}

export function DateField({ value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const text = formatDate(value)
    return (
      <input
        className="field-input field-input--date"
        type="date"
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        onChange={onChange ? (event) => onChange(event.target.value || null) : undefined}
      />
    )
  }

  const text = formatDate(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <time className="field-date" dateTime={text}>{text}</time>
}
