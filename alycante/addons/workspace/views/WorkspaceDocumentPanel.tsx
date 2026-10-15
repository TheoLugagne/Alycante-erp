import { useEffect, useRef } from 'react'
import { contentFieldForType, DocumentEditorBody, type DocumentEditorBodyProps } from '../../document/views/documentEditor'
import { createWikilinkExtensions } from '@/core/fields/richText/WikilinkExtension'
import { ModelFormPage, useModelFormContext } from '@/core/ModelFormPage'
import type { PageDefinition } from '@/core/types'
import type { TreeNode } from '@/core/components/TreeSidebar'
import { EmbeddedDatabaseBlocks } from './EmbeddedDatabaseBlock'
import { useEmbeddedDatabaseModal } from './EmbeddedDatabaseModal'
import { flattenTree } from './workspaceApi'
import { workspaceEditorExtensions } from '@/core/workspace/workspaceEditorExtensions'
import { useMemo } from 'react'
import { useWorkspacePdfBody } from './workspaceDocumentBody'

const DOCUMENT_PAGE: PageDefinition = {
  page_id: 'document.document.form',
  addon: 'document',
  type: 'form',
  path: '/document/documents/:id',
  model: 'document.document',
  api_prefix: 'document/documents',
  api_route: '/api/document/documents/<id>/',
  fields: ['name', 'content_type', 'content_html', 'content_markdown', 'content_text', 'icon', 'is_template'],
}

interface ContentSnapshot {
  content: string
  contentType: 'html' | 'markdown' | 'text' | 'pdf'
}

interface WorkspaceDocumentPanelProps {
  documentId: number
  pageOptions: TreeNode[]
  onContentChange?: (snapshot: ContentSnapshot) => void
  onPageSelect?: (pageId: number) => void
  onSave?: () => void
  saveOnLoad?: boolean
  onSaveOnLoadComplete?: () => void
  canManage?: boolean
}

function EmbeddedBlocksFromEditor() {
  const { values } = useModelFormContext()
  const contentField = contentFieldForType(values.content_type)
  const content = values[contentField]
  if (values.content_type !== 'html') {
    return null
  }
  return <EmbeddedDatabaseBlocks contentHtml={content == null ? '' : String(content)} />
}

function ContentSnapshotBridge({
  onChange,
}: {
  onChange?: (snapshot: ContentSnapshot) => void
}) {
  const { values } = useModelFormContext()
  const contentType =
    values.content_type === 'html'
      ? 'html'
      : values.content_type === 'markdown'
        ? 'markdown'
        : values.content_type === 'text'
          ? 'text'
          : values.content_type === 'pdf'
            ? 'pdf'
            : 'markdown'
  const contentField = contentFieldForType(values.content_type)
  const content = values[contentField]

  useEffect(() => {
    onChange?.({
      content: content == null ? '' : String(content),
      contentType,
    })
  }, [content, contentType, onChange])

  return null
}

function AutoSaveOnLoad({
  enabled,
  onComplete,
}: {
  enabled?: boolean
  onComplete?: () => void
}) {
  const { loading, saving, save, afterSave, values } = useModelFormContext()
  const triggeredRef = useRef(false)
  const pdf = values.content_type === 'pdf'

  useEffect(() => {
    if (!enabled || pdf || loading || saving || triggeredRef.current) {
      return
    }

    triggeredRef.current = true
    void save().then((saved) => {
      if (saved && afterSave) {
        afterSave(saved)
      }
      onComplete?.()
    })
  }, [afterSave, enabled, loading, onComplete, pdf, save, saving])

  return null
}

function AutoSaveOnChange({
  documentId,
  enabled,
  debounceMs = 800,
}: {
  documentId: number
  enabled?: boolean
  debounceMs?: number
}) {
  const { values, isFormChanged, loading, save, afterSave } = useModelFormContext()
  const pdf = values.content_type === 'pdf'
  const timerRef = useRef<number | null>(null)
  const saveRef = useRef(save)
  const afterSaveRef = useRef(afterSave)

  saveRef.current = save
  afterSaveRef.current = afterSave

  useEffect(() => {
    if (timerRef.current != null) {
      window.clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }, [documentId])

  useEffect(() => {
    if (!enabled || pdf || loading || !isFormChanged) {
      if (timerRef.current != null) {
        window.clearTimeout(timerRef.current)
        timerRef.current = null
      }
      return
    }

    if (timerRef.current != null) {
      window.clearTimeout(timerRef.current)
    }

    timerRef.current = window.setTimeout(() => {
      timerRef.current = null
      void saveRef.current().then((saved) => {
        if (saved) {
          afterSaveRef.current?.(saved)
        }
      })
    }, debounceMs)

    return () => {
      if (timerRef.current != null) {
        window.clearTimeout(timerRef.current)
        timerRef.current = null
      }
    }
  }, [debounceMs, documentId, enabled, isFormChanged, loading, pdf, values])

  return null
}

function DocumentTemplateToggle() {
  const { values, setFieldValue } = useModelFormContext()

  return (
    <label className="document-editor__template-toggle">
      <input
        type="checkbox"
        checked={Boolean(values.is_template)}
        onChange={(event) => setFieldValue('is_template', event.target.checked)}
      />
      <span>Use as page template</span>
    </label>
  )
}

export function WorkspaceDocumentPanel({
  documentId,
  pageOptions,
  onContentChange,
  onPageSelect,
  onSave,
  saveOnLoad = false,
  onSaveOnLoadComplete,
  canManage = false,
}: WorkspaceDocumentPanelProps) {
  const wikiPages = useMemo(
    () =>
      pageOptions.map((page) => ({
        id: page.id,
        name: page.name,
        icon: page.icon,
      })),
    [pageOptions],
  )

  const wikilinkExtensions = useMemo(
    () =>
      createWikilinkExtensions({
        pages: wikiPages,
        onPageSelect: onPageSelect
          ? (page) => onPageSelect(Number(page.id))
          : undefined,
      }),
    [onPageSelect, wikiPages],
  )

  const editorExtensions = useMemo(
    () => [...workspaceEditorExtensions, ...wikilinkExtensions],
    [wikilinkExtensions],
  )

  const documentPage = useMemo(
    () => ({
      ...DOCUMENT_PAGE,
      create: canManage,
      write: canManage,
      delete: canManage,
    }),
    [canManage],
  )

  const embeddedModal = useEmbeddedDatabaseModal(documentId)

  return (
    <>
      <ModelFormPage page={documentPage} recordIdOverride={documentId} stayOnPage afterSave={onSave}>
        <AutoSaveOnLoad enabled={saveOnLoad && canManage} onComplete={onSaveOnLoadComplete} />
        <AutoSaveOnChange documentId={documentId} enabled={canManage} />
        <ContentSnapshotBridge onChange={onContentChange} />
        <WorkspaceDocumentEditor
          documentId={documentId}
          page={documentPage}
          editorExtensions={editorExtensions}
          wikiPages={wikiPages}
          onPageSelect={onPageSelect}
          canManage={canManage}
        />
      </ModelFormPage>
      {canManage ? embeddedModal : null}
    </>
  )
}

function WorkspaceDocumentEditor({
  documentId,
  page,
  editorExtensions,
  wikiPages,
  onPageSelect,
  canManage,
}: {
  documentId: number
  page: PageDefinition
  editorExtensions: DocumentEditorBodyProps['htmlEditorExtensions']
  wikiPages: DocumentEditorBodyProps['wikiPageOptions']
  onPageSelect?: (pageId: number) => void
  canManage: boolean
}) {
  const { values } = useModelFormContext()
  const renderPdf = useWorkspacePdfBody()

  if (values.content_type === 'pdf') {
    return renderPdf ? (
      <>{renderPdf(documentId)}</>
    ) : (
      <p className="page-status">Loading PDF…</p>
    )
  }

  return (
    <>
      <DocumentEditorBody
        page={page}
        htmlEditorExtensions={editorExtensions}
        wikiPageOptions={wikiPages}
        onPageSelect={onPageSelect}
        headerExtra={canManage ? <DocumentTemplateToggle /> : undefined}
        showCancel={false}
        showSettings={false}
        readOnly={!canManage}
      />
      <EmbeddedBlocksFromEditor />
    </>
  )
}

export function workspacePageOptions(tree: TreeNode[]): TreeNode[] {
  return flattenTree(tree)
}
