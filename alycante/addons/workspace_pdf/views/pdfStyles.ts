import pdfCss from '../styles/workspace-pdf.css?inline'

const PDF_STYLE_ID = 'alycante-workspace-pdf-css'

function ensureWorkspacePdfStyles() {
  if (typeof document === 'undefined') {
    return
  }
  let style = document.getElementById(PDF_STYLE_ID)
  if (!style) {
    style = document.createElement('style')
    style.id = PDF_STYLE_ID
    document.head.appendChild(style)
  }
  style.textContent = pdfCss
}

ensureWorkspacePdfStyles()
