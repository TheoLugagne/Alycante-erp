import type { Editor, Range } from '@tiptap/core'

export type ContentType = 'html' | 'markdown' | 'text'

export type TargetContentType = ContentType | 'all'

export type SlashCommandActionType = 'insert_text' | 'builtin'

export type EditorScope = 'document' | 'workspace'

/** Slash command metadata from the backend API. */
export interface SlashCommandConfig {
  id?: number
  sequence?: number
  title: string
  description: string
  keywords?: string | null
  target_content_type?: TargetContentType
  action_type?: SlashCommandActionType | null
  content_html?: string | null
  content_markdown?: string | null
  content_text?: string | null
  action_key?: string | null
  editor_scope?: EditorScope | null
  active?: boolean
}

export interface HtmlSlashCommandContext {
  editor: Editor
  range: Range
}

/** Context passed to markdown/text executors after the `/query` trigger is removed. */
export interface TextAreaSlashCommandContext {
  insertText: (text: string) => void
}

export interface SlashCommandExecutor {
  html?: (context: HtmlSlashCommandContext) => void
  markdown?: (context: TextAreaSlashCommandContext) => void
  text?: (context: TextAreaSlashCommandContext) => void
}

/** Menu item ready to use in an HTML TipTap slash suggestion list. */
export interface HtmlSlashCommandItem {
  actionKey: string
  title: string
  description: string
  keywords: string[]
  command: (context: HtmlSlashCommandContext) => void
}

/** Menu item ready to use in a markdown/text textarea slash menu. */
export interface TextAreaSlashCommandItem {
  actionKey: string
  title: string
  description: string
  keywords: string[]
  command: (context: TextAreaSlashCommandContext) => void
}

export type SlashCommandMenuItem = HtmlSlashCommandItem | TextAreaSlashCommandItem

export interface UseSlashCommandsResult<T extends ContentType> {
  commands: T extends 'html' ? HtmlSlashCommandItem[] : TextAreaSlashCommandItem[]
  loading: boolean
  error: string | null
}
