import type { FieldSnippetProps } from './types'

function formatScalar(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  return String(value)
}

export function TextField({ value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const text = formatScalar(value)
    return (
      <textarea
        className="field-input field-input--text"
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        rows={3}
        onChange={onChange ? (event) => onChange(event.target.value) : undefined}
      />
    )
  }

  const text = formatScalar(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <span className="field-text">{text}</span>
}
