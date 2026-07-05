import type { FieldSnippetProps } from './types'

function formatInteger(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  const number = Number(value)
  if (Number.isNaN(number)) {
    return String(value)
  }
  return String(Math.trunc(number))
}

export function IntegerField({ value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const text = formatInteger(value)
    return (
      <input
        className="field-input field-input--integer"
        type="number"
        step={1}
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        onChange={
          onChange
            ? (event) => {
                const next = event.target.value
                onChange(next === '' ? null : Number.parseInt(next, 10))
              }
            : undefined
        }
      />
    )
  }

  const text = formatInteger(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <span className="field-integer">{text}</span>
}
