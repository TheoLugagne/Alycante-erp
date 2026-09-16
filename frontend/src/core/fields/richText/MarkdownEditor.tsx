import { MarkdownDisplay } from './MarkdownDisplay'

export interface MarkdownEditorProps {
  value: string
  onChange: (value: string) => void
  className?: string
  height?: number
}

export function MarkdownEditor({ value, onChange, className, height = 240 }: MarkdownEditorProps) {
  return (
    <div className={className ?? 'field-markdown-editor'}>
      <textarea
        className="field-input field-markdown-editor__source"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        style={{ minHeight: height }}
      />
      <MarkdownDisplay markdown={value} className="field-markdown-editor__preview field-markdown" />
    </div>
  )
}
