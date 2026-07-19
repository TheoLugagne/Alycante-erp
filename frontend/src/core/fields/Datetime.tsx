import i18n from '@/i18n'
import type { FieldSnippetProps } from './types'

function formatDatetime(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  const text = String(value)
  const parsed = Date.parse(text)
  if (Number.isNaN(parsed)) {
    return text
  }
  return new Intl.DateTimeFormat(i18n.language).format(new Date(parsed))
}

function datetimeInputValue(value: unknown): string {
  if (value == null || value === '') {
    return ''
  }
  const text = String(value)
  const parsed = Date.parse(text)
  if (Number.isNaN(parsed)) {
    return text
  }
  const date = new Date(parsed)
  const pad = (part: number) => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function DatetimeField({ value, mode, onChange }: FieldSnippetProps) {
  if (mode === 'edit') {
    const text = datetimeInputValue(value)
    return (
      <input
        className="field-input field-input--datetime"
        type="datetime-local"
        value={onChange ? text : undefined}
        defaultValue={onChange ? undefined : text}
        onChange={onChange ? (event) => onChange(event.target.value || null) : undefined}
      />
    )
  }

  const text = formatDatetime(value)
  if (!text) {
    return <span className="field-empty">—</span>
  }
  return <time className="field-datetime">{text}</time>
}
