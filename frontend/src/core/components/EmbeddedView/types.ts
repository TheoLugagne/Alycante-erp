import type { ModelRecord } from '../../types'

export interface EmbeddedViewProps {
  modelName: string
  viewType: 'table' | 'kanban'
  fields: string[]
  records: ModelRecord[]
  groupByField?: string
  titleField?: string
  cardFields?: string[]
  loading?: boolean
  error?: string | null
  onRecordClick?: (record: ModelRecord) => void
  onRecordMove?: (recordId: number | string, targetValue: string | null) => void | Promise<void>
  fullViewHref?: string
  className?: string
}
