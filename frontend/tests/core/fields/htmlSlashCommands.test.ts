import { describe, expect, it, beforeEach } from 'vitest'
import {
  clearRegisteredSlashCommands,
  getRegisteredSlashCommands,
  htmlSlashCommands,
  registerSlashCommands,
} from '@/core/fields/richText/htmlSlashCommands'

describe('html slash command registry', () => {
  beforeEach(() => {
    clearRegisteredSlashCommands()
  })

  it('keeps core commands separate from registered addon commands', () => {
    registerSlashCommands([
      {
        title: 'Callout',
        description: 'Insert a callout block',
        command: () => {},
      },
    ])

    expect(getRegisteredSlashCommands()).toHaveLength(1)
    expect(htmlSlashCommands.some((item) => item.title === 'Callout')).toBe(false)
    expect(getRegisteredSlashCommands()[0]?.title).toBe('Callout')
  })
})
