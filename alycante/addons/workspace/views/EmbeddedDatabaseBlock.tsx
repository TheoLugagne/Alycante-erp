import { useCallback, useEffect, useState } from 'react'
import { EmbeddedView } from '@/core/components/EmbeddedView'
import { useListPageForModel } from '@/core/PagePathsContext'
import { patchModelRecord } from '@/core/api'
import type { ModelRecord } from '@/core/types'
import { extractEmbeddedDatabaseIds, fetchEmbeddedDatabaseRecords } from './workspaceApi'

interface EmbeddedDatabaseBlockProps {
  embeddedDatabaseId: number
  onRecordClick?: (record: ModelRecord) => void
}

export function EmbeddedDatabaseBlock({
  embeddedDatabaseId,
  onRecordClick,
}: EmbeddedDatabaseBlockProps) {
  const [payload, setPayload] = useState<Awaited<ReturnType<typeof fetchEmbeddedDatabaseRecords>> | null>(
    null,
  )
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const listPage = useListPageForModel(payload?.model_name)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchEmbeddedDatabaseRecords(embeddedDatabaseId)
      setPayload(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load embedded database.')
      setPayload(null)
    } finally {
      setLoading(false)
    }
  }, [embeddedDatabaseId])

  useEffect(() => {
    void load()
  }, [load])

  const fields =
    payload?.records.length && payload.records[0]
      ? Object.keys(payload.records[0]).filter((key) => key !== 'id').slice(0, 6)
      : ['name']

  const groupByField =
    payload?.view_type === 'kanban' && listPage?.kanban?.groupBy
      ? listPage.kanban.groupBy
      : undefined

  const handleRecordMove = useCallback(
    async (recordId: number | string, targetValue: string | null) => {
      if (!payload?.model_name || !groupByField) {
        return
      }
      await patchModelRecord(payload.model_name, Number(recordId), {
        [groupByField]: targetValue,
      })
      await load()
    },
    [groupByField, load, payload?.model_name],
  )

  if (!payload && !loading && error) {
    return (
      <div className="embedded-database-block embedded-database-block--error">
        <p>{error}</p>
      </div>
    )
  }

  return (
    <div className="embedded-database-block" data-embedded-database-id={embeddedDatabaseId}>
      <EmbeddedView
        modelName={payload?.model_name ?? 'core.users'}
        viewType={payload?.view_type ?? 'table'}
        fields={fields}
        records={payload?.records ?? []}
        groupByField={groupByField}
        titleField={listPage?.kanban?.titleField ?? 'name'}
        cardFields={listPage?.kanban?.cardFields ?? fields.slice(0, 3)}
        loading={loading}
        error={error}
        onRecordClick={onRecordClick}
        onRecordMove={groupByField ? handleRecordMove : undefined}
        fullViewHref={listPage?.path}
      />
    </div>
  )
}

interface EmbeddedDatabaseBlocksProps {
  contentHtml: string
}

export function EmbeddedDatabaseBlocks({ contentHtml }: EmbeddedDatabaseBlocksProps) {
  const ids = extractEmbeddedDatabaseIds(contentHtml)

  if (ids.length === 0) {
    return null
  }

  return (
    <div className="embedded-database-blocks">
      {ids.map((id) => (
        <EmbeddedDatabaseBlock key={id} embeddedDatabaseId={id} />
      ))}
    </div>
  )
}
