import type { ReactNode } from 'react'
import type {
  ActionDefinition,
  ActionPlacement,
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

export interface ActionBarProps {
  actions?: ActionDefinition[]
  placement?: ActionPlacement
  createPath?: string
  createEnabled?: boolean
  onRefresh?: () => void
  onCustomAction?: (action: ActionDefinition) => void
  selectedCount?: number
  refreshing?: boolean
  disabled?: boolean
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
  children?: ReactNode
  actionBar?: ReactNode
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
  children: ReactNode
  actionBar?: ReactNode
}
