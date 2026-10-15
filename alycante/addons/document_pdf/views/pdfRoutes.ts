export const PDF_IMPORT_URL = '/api/document_pdf/import/'
export const DOCUMENTS_LIST_PATH = '/document/documents'

export function pdfFileUrl(documentId: string | number): string {
  return `/api/document_pdf/documents/${documentId}/file/`
}

export function pdfViewerPath(documentId: string | number): string {
  return `/document/pdf/${documentId}`
}

export function documentRecordUrl(documentId: string | number): string {
  return `/api/document/documents/${documentId}/`
}

export function documentFormPath(documentId: string | number): string {
  return `/document/documents/${documentId}`
}

export function importedDocumentId(body: unknown): number | null {
  if (body == null || typeof body !== 'object') {
    return null
  }
  const id = (body as { id?: unknown }).id
  const numeric = typeof id === 'number' ? id : typeof id === 'string' ? Number(id) : Number.NaN
  if (!Number.isInteger(numeric) || numeric <= 0) {
    return null
  }
  return numeric
}
