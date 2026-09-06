import type { Editor, Range } from '@tiptap/core'
import { normalizeEditorLinkUrl } from './editorLinkUtils'
import type {
  ContentType,
  HtmlSlashCommandItem,
  SlashCommandActionType,
  SlashCommandConfig,
  SlashCommandExecutor,
  TextAreaSlashCommandItem,
} from './slashCommandTypes'

const slashCommandExecutors: Record<string, SlashCommandExecutor> = {}

function htmlChain(editor: Editor, range: Range) {
  return editor.chain().focus().deleteRange(range)
}

function promptLinkInsertion(
  insert: (href: string, label: string) => void,
): void {
  const url = window.prompt('Link URL', 'https://')
  if (url === null || url.trim() === '') {
    return
  }
  const href = normalizeEditorLinkUrl(url)
  insert(href, url.trim())
}

export function registerSlashCommandExecutor(
  key: string,
  executor: SlashCommandExecutor,
): void {
  slashCommandExecutors[key] = executor
}

registerSlashCommandExecutor('link', {
  html: ({ editor, range }) => {
    promptLinkInsertion((href, label) => {
      htmlChain(editor, range)
        .insertContent(`<a href="${href}">${label}</a>`)
        .run()
    })
  },
  markdown: ({ insertText }) => {
    promptLinkInsertion((href, label) => {
      insertText(`[${label}](${href})`)
    })
  },
  text: ({ insertText }) => {
    promptLinkInsertion((href, label) => {
      insertText(`${label}: ${href}`)
    })
  },
})

export function getSlashCommandExecutor(actionKey: string): SlashCommandExecutor | undefined {
  return slashCommandExecutors[actionKey]
}

export function getRegisteredSlashCommandKeys(): string[] {
  return Object.keys(slashCommandExecutors).sort()
}

function hasInsertTextContent(config: SlashCommandConfig): boolean {
  return Boolean(
    config.content_html?.trim()
      || config.content_markdown?.trim()
      || config.content_text?.trim(),
  )
}

export function resolveSlashCommandActionType(
  config: SlashCommandConfig,
): SlashCommandActionType {
  if (config.action_type === 'builtin' || config.action_type === 'insert_text') {
    return config.action_type
  }
  if (hasInsertTextContent(config)) {
    return 'insert_text'
  }
  return 'builtin'
}

export function buildInsertTextExecutor(
  config: SlashCommandConfig,
): SlashCommandExecutor | undefined {
  const executor: SlashCommandExecutor = {}

  if (config.content_html?.trim()) {
    const content = config.content_html
    executor.html = ({ editor, range }) => {
      htmlChain(editor, range).insertContent(content).run()
    }
  }

  if (config.content_markdown?.trim()) {
    const content = config.content_markdown
    executor.markdown = ({ insertText }) => {
      insertText(content)
    }
  }

  if (config.content_text?.trim()) {
    const content = config.content_text
    executor.text = ({ insertText }) => {
      insertText(content)
    }
  }

  if (!executor.html && !executor.markdown && !executor.text) {
    return undefined
  }

  return executor
}

export function resolveSlashCommandExecutor(
  config: SlashCommandConfig,
): SlashCommandExecutor | undefined {
  const actionType = resolveSlashCommandActionType(config)
  if (actionType === 'insert_text') {
    return buildInsertTextExecutor(config)
  }
  const actionKey = config.action_key?.trim()
  if (!actionKey) {
    return undefined
  }
  return getSlashCommandExecutor(actionKey)
}

export function resolveSlashCommandActionKey(config: SlashCommandConfig): string {
  const actionKey = config.action_key?.trim()
  if (actionKey) {
    return actionKey
  }
  if (config.id != null) {
    return `insert_${config.id}`
  }
  return config.title.trim().toLowerCase().replace(/\s+/g, '_')
}

export function parseSlashCommandKeywords(
  keywords: SlashCommandConfig['keywords'],
): string[] {
  if (!keywords) {
    return []
  }
  return keywords
    .split(',')
    .map((keyword) => keyword.trim())
    .filter(Boolean)
}

export function buildHtmlSlashCommandItems(
  configs: readonly SlashCommandConfig[],
): HtmlSlashCommandItem[] {
  return buildSlashCommandItemsForType(configs, 'html') as HtmlSlashCommandItem[]
}

export function buildTextAreaSlashCommandItems(
  configs: readonly SlashCommandConfig[],
  contentType: 'markdown' | 'text',
): TextAreaSlashCommandItem[] {
  return buildSlashCommandItemsForType(
    configs,
    contentType,
  ) as TextAreaSlashCommandItem[]
}

function buildSlashCommandItemsForType(
  configs: readonly SlashCommandConfig[],
  contentType: ContentType,
): Array<HtmlSlashCommandItem | TextAreaSlashCommandItem> {
  const items: Array<HtmlSlashCommandItem | TextAreaSlashCommandItem> = []

  for (const config of configs) {
    const executor = resolveSlashCommandExecutor(config)
    if (!executor) {
      continue
    }

    const run = executor[contentType]
    if (!run) {
      continue
    }

    items.push({
      actionKey: resolveSlashCommandActionKey(config),
      title: config.title,
      description: config.description,
      keywords: parseSlashCommandKeywords(config.keywords),
      command: run as HtmlSlashCommandItem['command'] & TextAreaSlashCommandItem['command'],
    })
  }

  return items
}

export function filterSlashCommandMenuItems<
  T extends HtmlSlashCommandItem | TextAreaSlashCommandItem,
>(items: readonly T[], query: string): T[] {
  const normalized = query.trim().toLowerCase()
  if (!normalized) {
    return [...items]
  }

  return items.filter((item) => {
    const haystack = [item.title, item.description, ...item.keywords].join(' ').toLowerCase()
    return haystack.includes(normalized)
  })
}
