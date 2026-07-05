import type { FieldSnippetProps } from './types'

function formatScalar(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  return String(value)
}

export function CharField({ value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const text = formatScalar(value)
    return (
      <input
        className="field-input field-input--char"
        type="text"
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        readOnly={false}
        onChange={onChange ? (event) => onChange(event.target.value) : undefined}
      />
    )
  }

  const text = formatScalar(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <span className="field-char">{text}</span>
}
