import MDEditor from '@uiw/react-md-editor'
import '@uiw/react-md-editor/markdown-editor.css'

export interface MarkdownEditorProps {
  value: string
  onChange: (value: string) => void
  className?: string
  height?: number
}

export function MarkdownEditor({ value, onChange, className, height = 240 }: MarkdownEditorProps) {
  return (
    <div className={className ?? 'field-markdown-editor'} data-color-mode="light">
      <MDEditor
        value={value}
        onChange={(nextValue) => onChange(nextValue ?? '')}
        preview="live"
        height={height}
        visibleDragbar={false}
      />
    </div>
  )
}
