import { lazy, Suspense } from 'react'
import type { HtmlEditorProps } from './HtmlEditor'

const HtmlEditor = lazy(async () => {
  const mod = await import('./HtmlEditor')
  return { default: mod.HtmlEditor }
})

export function LazyHtmlEditor(props: HtmlEditorProps) {
  const fallbackClass = ['field-html-editor', props.className].filter(Boolean).join(' ')
  return (
    <Suspense fallback={<div className={fallbackClass} />}>
      <HtmlEditor {...props} />
    </Suspense>
  )
}
