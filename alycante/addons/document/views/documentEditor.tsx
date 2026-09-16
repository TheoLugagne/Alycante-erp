import documentCss from '../styles/document.css?inline'

const DOCUMENT_STYLE_ID = 'alycante-document-css'

function ensureDocumentStyles() {
  if (typeof document === 'undefined') return
  if (document.getElementById(DOCUMENT_STYLE_ID)) return
  const style = document.createElement('style')
  style.id = DOCUMENT_STYLE_ID
  style.textContent = documentCss
  document.head.appendChild(style)
}

ensureDocumentStyles()

export {
  DocumentEditorBody,
  DocumentContentEditor,
  contentFieldForType,
} from '@/core/components/DocumentEditor'
export type {
  DocumentEditorBodyProps,
  DocumentContentEditorProps,
} from '@/core/components/DocumentEditor'
