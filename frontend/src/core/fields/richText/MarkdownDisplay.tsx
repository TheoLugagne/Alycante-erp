import ReactMarkdown from 'react-markdown'

export interface MarkdownDisplayProps {
  markdown: string
  className?: string
}

export function MarkdownDisplay({ markdown, className }: MarkdownDisplayProps) {
  if (!markdown) {
    return null
  }

  return (
    <div className={className}>
      <ReactMarkdown>{markdown}</ReactMarkdown>
    </div>
  )
}
