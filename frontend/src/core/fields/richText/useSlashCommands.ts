import { useEffect, useMemo, useState } from 'react'
import { dedupedFetchJson } from '../../api'
import {
  buildHtmlSlashCommandItems,
  buildTextAreaSlashCommandItems,
} from './slashCommandExecutors'
import type {
  ContentType,
  EditorScope,
  SlashCommandConfig,
  UseSlashCommandsResult,
} from './slashCommandTypes'

const SLASH_COMMANDS_API = '/api/document/slash/commands/'

type SlashCommandsCacheKey = `${ContentType}:${EditorScope}`

const commandsCache = new Map<SlashCommandsCacheKey, Promise<SlashCommandConfig[]>>()

export function clearSlashCommandsCache(): void {
  commandsCache.clear()
}

async function fetchSlashCommands(
  contentType: ContentType,
  editorScope: EditorScope,
): Promise<SlashCommandConfig[]> {
  const cacheKey: SlashCommandsCacheKey = `${contentType}:${editorScope}`
  const cached = commandsCache.get(cacheKey)
  if (cached) {
    return cached
  }

  const params = new URLSearchParams({
    target_content_type: contentType,
    editor_scope: editorScope,
  })
  const url = `${SLASH_COMMANDS_API}?${params.toString()}`
  const promise = dedupedFetchJson<SlashCommandConfig[]>(url)
  commandsCache.set(cacheKey, promise)

  try {
    return await promise
  } catch (error) {
    commandsCache.delete(cacheKey)
    throw error
  }
}

export function useSlashCommands(
  contentType: 'html',
  editorScope?: EditorScope,
): UseSlashCommandsResult<'html'>
export function useSlashCommands(
  contentType: 'markdown' | 'text',
  editorScope?: EditorScope,
): UseSlashCommandsResult<'markdown' | 'text'>
export function useSlashCommands(
  contentType: ContentType,
  editorScope: EditorScope = 'document',
): UseSlashCommandsResult<ContentType> {
  const [configs, setConfigs] = useState<SlashCommandConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    void fetchSlashCommands(contentType, editorScope)
      .then((rows) => {
        if (!cancelled) {
          setConfigs(rows)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setConfigs([])
          setError(err instanceof Error ? err.message : 'Failed to load slash commands.')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [contentType, editorScope])

  const commands = useMemo(() => {
    if (contentType === 'html') {
      return buildHtmlSlashCommandItems(configs)
    }
    return buildTextAreaSlashCommandItems(configs, contentType)
  }, [configs, contentType])

  return { commands, loading, error } as UseSlashCommandsResult<ContentType>
}
