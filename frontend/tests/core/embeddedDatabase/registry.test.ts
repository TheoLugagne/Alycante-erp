import { describe, expect, it, beforeEach } from 'vitest'
import {
  clearEmbeddedModelShortcuts,
  getEmbeddedModelShortcuts,
  registerEmbeddedModelShortcuts,
} from '@/core/embeddedDatabase/registry'

describe('embeddedDatabase registry', () => {
  beforeEach(() => {
    clearEmbeddedModelShortcuts()
  })

  it('collects shortcuts registered by addons', () => {
    registerEmbeddedModelShortcuts([
      { model: 'project.task', label: 'Project tasks', viewType: 'kanban' },
      { model: 'project.project', label: 'Projects', viewType: 'table' },
    ])

    expect(getEmbeddedModelShortcuts()).toEqual([
      { model: 'project.task', label: 'Project tasks', viewType: 'kanban' },
      { model: 'project.project', label: 'Projects', viewType: 'table' },
    ])
  })
})
