export type PageType = 'list' | 'detail' | 'form' | 'custom'

export type ActionType = 'refresh' | 'navigate' | 'api' | 'custom'

export type ActionPlacement = 'toolbar' | 'row' | 'header'

export type ActionVisibility = 'always' | 'single' | 'multi'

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

export interface FieldSpec {
  name: string
  widget?: string
}

export interface PageDefinitionInput {
  id: string
  name?: string
  type: PageType
  model?: string
  path: string
  fields?: string[]
  search?: Record<string, string>
  actions?: ActionDefinition[]
  api_prefix?: string
  api_route?: string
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
  api_prefix?: string
  api_route?: string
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
