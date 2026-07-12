import type { FieldSnippetProps } from './types'

function formatScalar(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  return String(value)
}

export function CharField({ field, value, mode, onChange }: FieldSnippetProps) {
  const isPassword = field.password === true

  if (mode === 'edit') {
    const text = isPassword ? '' : formatScalar(value)
    return (
      <input
        className="field-input field-input--char"
        type={isPassword ? 'password' : 'text'}
        autoComplete={isPassword ? 'new-password' : undefined}
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        readOnly={false}
        onChange={onChange ? (event) => onChange(event.target.value) : undefined}
      />
    )
  }

  if (isPassword) {
    return <span className="field-empty">—</span>
  }

  const text = formatScalar(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <span className="field-char">{text}</span>
}
