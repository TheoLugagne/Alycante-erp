import pdfCss from '../styles/document-pdf.css?inline'

const PDF_STYLE_ID = 'alycante-document-pdf-css'

function ensurePdfStyles() {
  if (typeof document === 'undefined') {
    return
  }
  if (document.getElementById(PDF_STYLE_ID)) {
    return
  }
  const style = document.createElement('style')
  style.id = PDF_STYLE_ID
  style.textContent = pdfCss
  document.head.appendChild(style)
}

ensurePdfStyles()
