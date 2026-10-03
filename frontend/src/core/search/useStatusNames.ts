import { useCallback, useEffect, useState } from 'react'
import { fetchModelRecordsRead } from '../api'
import { rememberableStatusName } from './searchValueDomain'

export function useStatusNames(ids: number[]): {
  names: Map<number, string>
  rememberStatusName: (value: unknown) => void
} {
  const [names, setNames] = useState<Map<number, string>>(() => new Map())

  const rememberStatusName = useCallback((value: unknown) => {
    const remembered = rememberableStatusName(value)
    if (!remembered) {
      return
    }
    setNames((current) => {
      if (current.get(remembered.id) === remembered.name) {
        return current
      }
      const next = new Map(current)
      next.set(remembered.id, remembered.name)
      return next
    })
  }, [])

  const missingKey = ids
    .filter((id) => id > 0 && !names.has(id))
    .sort((left, right) => left - right)
    .join(',')

  useEffect(() => {
    if (!missingKey) {
      return
    }
    let cancelled = false
    const missingIds = missingKey.split(',').map((id) => Number(id))
    void fetchModelRecordsRead('project.status', missingIds, ['name'])
      .then((records) => {
        if (cancelled) {
          return
        }
        setNames((current) => {
          const next = new Map(current)
          let changed = false
          for (const record of records) {
            const name = typeof record.name === 'string' ? record.name.trim() : ''
            if (!name || next.get(record.id) === name) {
              continue
            }
            next.set(record.id, name)
            changed = true
          }
          return changed ? next : current
        })
      })
      .catch(() => {
        // Keep the id visible when the status name cannot be loaded.
      })
    return () => {
      cancelled = true
    }
  }, [missingKey])

  return { names, rememberStatusName }
}
