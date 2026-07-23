import { useEffect } from 'react'
import { DocumentEditorBody } from '@/core/components/DocumentEditor'
import { contentFieldForType } from '@/core/components/DocumentEditor/documentEditorShared'
import { createWikilinkExtensions } from '@/core/fields/richText/WikilinkExtension'
import { ModelFormPage, useModelFormContext } from '@/core/ModelFormPage'
import type { PageDefinition } from '@/core/types'
import type { TreeNode } from '@/core/components/TreeSidebar'
import { EmbeddedDatabaseBlocks } from './EmbeddedDatabaseBlock'
import { useEmbeddedDatabaseModal } from './EmbeddedDatabaseModal'
import { flattenTree } from './workspaceApi'
import { workspaceEditorExtensions } from '@/core/workspace/workspaceEditorExtensions'
import { useMemo } from 'react'

const DOCUMENT_PAGE: PageDefinition = {
  page_id: 'document.document.form',
  addon: 'document',
  type: 'form',
  path: '/document/documents/:id',
  model: 'document.document',
  api_prefix: 'document/documents',
  api_route: '/api/document/documents/<id>/',
  fields: ['name', 'content_type', 'content_html', 'content_markdown', 'content_text', 'icon'],
}

interface ContentSnapshot {
  content: string
  contentType: 'html' | 'markdown' | 'text'
}

interface WorkspaceDocumentPanelProps {
  documentId: number
  pageOptions: TreeNode[]
  onContentChange?: (snapshot: ContentSnapshot) => void
  onPageSelect?: (pageId: number) => void
  onSave?: () => void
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
      : values.content_type === 'text'
        ? 'text'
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

export function WorkspaceDocumentPanel({
  documentId,
  pageOptions,
  onContentChange,
  onPageSelect,
  onSave,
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

  const embeddedModal = useEmbeddedDatabaseModal(documentId)

  return (
    <>
      <ModelFormPage page={DOCUMENT_PAGE} recordIdOverride={documentId} stayOnPage afterSave={onSave}>
        <ContentSnapshotBridge onChange={onContentChange} />
        <DocumentEditorBody
          page={DOCUMENT_PAGE}
          htmlEditorExtensions={editorExtensions}
          wikiPageOptions={wikiPages}
          showCancel={false}
          showSettings={false}
        />
        <EmbeddedBlocksFromEditor />
      </ModelFormPage>
      {embeddedModal}
    </>
  )
}

export function workspacePageOptions(tree: TreeNode[]): TreeNode[] {
  return flattenTree(tree)
}
