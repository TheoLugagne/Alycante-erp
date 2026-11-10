export type PageType = 'list' | 'form' | 'kanban' | 'calendar'

export type CollectionViewMode = 'list' | 'kanban' | 'calendar'

export type ActionType = 'refresh' | 'navigate' | 'api' | 'custom'

export type ActionPlacement = 'toolbar' | 'row' | 'header'

export type ActionVisibility = 'always' | 'single' | 'multi' | 'selected'

export interface ActionDefinition {
  id: string
  label: string
  type: ActionType
  icon?: string
  route?: string
  method?: 'POST' | 'PATCH' | 'DELETE'
  api?: string
  confirm?: string
  placement?: ActionPlacement
  visible?: ActionVisibility
}

export type FieldSpecPosition = 'left' | 'right' | 'full'

export interface FormTab {
  id: string
  label: string
  /** Tab bar order. Lower comes first. Defaults to 10. */
  sequence?: number
}

export interface FieldSpec {
  name: string
  /** Column in the generated form grid. Omitted fields fill the next open cell, left then right. */
  pos?: FieldSpecPosition
  /** Tab id. Omitted fields stay in the header grid above the tabs. */
  tab?: string
  /** Order within the header or within one tab. Lower comes first. Defaults to 10. */
  sequence?: number
  widget?: string
  options?: {
    edit?: 'full' | 'link' | 'readonly'
    /** Hide the create action in relational pickers. */
    no_create?: boolean
    /** Open create in a modal (default true). Set false to navigate to the full-page create form. */
    create_in_modal?: boolean
  }
  domain?: unknown[]
}

export interface PageExtension {
  page_id: string
  addon: string
  component?: string
  sequence: number
}

export type PageFieldInput = string | FieldSpec

export interface KanbanConfig {
  groupBy: string
  titleField: string
  cardFields: string[]
  groupByDomain?: unknown[]
}

export interface CalendarConfig {
  dateStart: string
  dateStop?: string
  titleField: string
  colorField?: string
  allDayField?: string
}

export interface PageDefinitionInput {
  id: string
  type: PageType
  name?: string
  model?: string
  path?: string
  inherit?: string
  sequence?: number
  fields?: PageFieldInput[]
  search?: Record<string, string>
  actions?: ActionDefinition[]
  create?: boolean
  delete?: boolean
  write?: boolean
  api_prefix?: string
  api_route?: string
  kanban?: KanbanConfig
  calendar?: CalendarConfig
  tabs?: FormTab[]
}

export interface PageDefinition {
  page_id: string
  type: PageType
  path: string
  addon: string
  name?: string
  model?: string
  component?: string
  fields?: string[]
  field_specs?: FieldSpec[]
  search?: Record<string, string>
  actions?: ActionDefinition[]
  create?: boolean
  delete?: boolean
  write?: boolean
  api_prefix?: string
  api_route?: string
  kanban?: KanbanConfig
  calendar?: CalendarConfig
  tabs?: FormTab[]
  extensions?: PageExtension[]
}

export interface MenuNode {
  entry_id: string
  name: string
  page_id?: string
  frontend_path?: string
  api_route?: string
  children: MenuNode[]
}

export interface AddonPageProps {
  page: PageDefinition
}

export interface StyleDefinition {
  addon: string
  path: string
  href: string
}

export type ModelRecord = Record<string, unknown> & { id?: number | string }

export interface DetailNavigationState {
  record?: ModelRecord
}
