import type { ReactNode } from 'react'
import type { CalendarMode } from '../calendarUtils'
import type {
  ActionDefinition,
  ActionPlacement,
  CollectionViewMode,
  ModelRecord,
  PageDefinition,
} from '../types'

export type { ActionDefinition, ActionPlacement, ActionType, ActionVisibility } from '../types'

export interface ViewPageLayoutProps {
  moduleTitle: string
  title: string
  subtitle?: string
  backLink?: { to: string; label?: string }
  toolbar?: ReactNode
  actionBar?: ReactNode
  status?: ReactNode
  children: ReactNode
  className?: string
}

export interface ViewModeOption {
  id: CollectionViewMode
  label: string
}

export interface ActionBarProps {
  actions?: ActionDefinition[]
  placement?: ActionPlacement
  createPath?: string
  createEnabled?: boolean
  deleteEnabled?: boolean
  onRefresh?: () => void
  onDelete?: () => void | Promise<void>
  onCustomAction?: (action: ActionDefinition) => void
  selectedCount?: number
  selectedIds?: number[]
  refreshing?: boolean
  deleting?: boolean
  deleteRequiresSelection?: boolean
  disabled?: boolean
  viewModes?: ViewModeOption[]
  activeViewMode?: CollectionViewMode
  onViewModeChange?: (mode: CollectionViewMode) => void
}

export interface ListViewTemplateProps {
  page: PageDefinition
  rows: ModelRecord[]
  columns: string[]
  loading?: boolean
  refreshing?: boolean
  error?: string | null
  onRefresh?: () => void
  detailPath?: string
  selectable?: boolean
  selectedIds?: number[]
  onToggleRow?: (row: ModelRecord) => void
  onToggleAll?: () => void
  onDelete?: () => void | Promise<void>
  deleting?: boolean
  children?: ReactNode
  actionBar?: ReactNode
  filters?: ReactNode
  onVisibleColumnsChange?: (columns: string[]) => void
}

export interface KanbanViewTemplateProps {
  page: PageDefinition
  rows: ModelRecord[]
  loading?: boolean
  refreshing?: boolean
  error?: string | null
  onRefresh?: () => void
  onMoveRecord: (recordId: number | string, targetValue: string | null) => void | Promise<void>
  movingRecordId?: number | string | null
  children?: ReactNode
  actionBar?: ReactNode
  filters?: ReactNode
}

export interface CalendarViewTemplateProps {
  page: PageDefinition
  rows: ModelRecord[]
  mode: CalendarMode
  anchor: Date
  loading?: boolean
  refreshing?: boolean
  error?: string | null
  onRefresh?: () => void
  onModeChange: (mode: CalendarMode) => void
  onAnchorChange: (anchor: Date) => void
  onMoveRecord: (
    recordId: number | string,
    patch: Record<string, string>,
    spanKey: string,
  ) => void | Promise<void>
  movingKey?: string | null
  children?: ReactNode
  actionBar?: ReactNode
  filters?: ReactNode
}

export interface DetailViewTemplateProps {
  page: PageDefinition
  record: ModelRecord
  recordId?: string
  columns: string[]
  listPath: string
  loading?: boolean
  error?: string | null
  onRefresh?: () => void
  children?: ReactNode
  actionBar?: ReactNode
}

export interface FormViewTemplateProps {
  page: PageDefinition
  listPath?: string
  loading?: boolean
  error?: string | null
  onSave?: () => void
  onCancel?: () => void
  saving?: boolean
  deleteEnabled?: boolean
  onDelete?: () => void | Promise<void>
  deleting?: boolean
  children: ReactNode
  actionBar?: ReactNode
}
