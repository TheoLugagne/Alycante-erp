import type { FieldSnippetProps } from './types'

function formatFloat(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  const number = Number(value)
  if (Number.isNaN(number)) {
    return String(value)
  }
  return String(number)
}

export function FloatField({ value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const text = formatFloat(value)
    return (
      <input
        className="field-input field-input--float"
        type="number"
        step="any"
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        onChange={
          onChange
            ? (event) => {
                const next = event.target.value
                onChange(next === '' ? null : Number.parseFloat(next))
              }
            : undefined
        }
      />
    )
  }

  const text = formatFloat(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <span className="field-float">{text}</span>
}
