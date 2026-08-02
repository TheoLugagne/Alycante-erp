import { useEffect, useMemo, useState } from 'react'
import { dedupedFetchJson } from '../../api'
import {
  buildHtmlSlashCommandItems,
  buildTextAreaSlashCommandItems,
} from './slashCommandExecutors'
import type {
  ContentType,
  SlashCommandConfig,
  UseSlashCommandsResult,
} from './slashCommandTypes'

const SLASH_COMMANDS_API = '/api/document/slash/commands/'

const commandsCache = new Map<ContentType, Promise<SlashCommandConfig[]>>()

export function clearSlashCommandsCache(): void {
  commandsCache.clear()
}

async function fetchSlashCommands(contentType: ContentType): Promise<SlashCommandConfig[]> {
  const cached = commandsCache.get(contentType)
  if (cached) {
    return cached
  }

  const url = `${SLASH_COMMANDS_API}?target_content_type=${encodeURIComponent(contentType)}`
  const promise = dedupedFetchJson<SlashCommandConfig[]>(url)
  commandsCache.set(contentType, promise)

  try {
    return await promise
  } catch (error) {
    commandsCache.delete(contentType)
    throw error
  }
}

export function useSlashCommands(contentType: 'html'): UseSlashCommandsResult<'html'>
export function useSlashCommands(
  contentType: 'markdown' | 'text',
): UseSlashCommandsResult<'markdown' | 'text'>
export function useSlashCommands(contentType: ContentType): UseSlashCommandsResult<ContentType> {
  const [configs, setConfigs] = useState<SlashCommandConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    void fetchSlashCommands(contentType)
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
  }, [contentType])

  const commands = useMemo(() => {
    if (contentType === 'html') {
      return buildHtmlSlashCommandItems(configs)
    }
    return buildTextAreaSlashCommandItems(configs, contentType)
  }, [configs, contentType])

  return { commands, loading, error } as UseSlashCommandsResult<ContentType>
}
