import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ActionBar } from '@/core/templates/ActionBar'
import { resolveActionApi } from '@/core/templates/actionUrl'
import type { ActionDefinition } from '@/core/templates/types'

function renderActionBar(props: Parameters<typeof ActionBar>[0] = {}) {
  return renderToStaticMarkup(
    createElement(MemoryRouter, null, createElement(ActionBar, props)),
  )
}

describe('ActionBar default Create button', () => {
  it('renders Create link when createPath is set and createEnabled', () => {
    const markup = renderActionBar({ createPath: '/demo/contacts/new' })

    expect(markup).toContain('action-bar__btn--primary')
    expect(markup).toContain('Create')
    expect(markup).toContain('href="/demo/contacts/new"')
  })

  it('hides Create when createEnabled is false', () => {
    const markup = renderActionBar({
      createPath: '/demo/contacts/new',
      createEnabled: false,
    })

    expect(markup).not.toContain('Create')
    expect(markup).not.toContain('action-bar__btn--primary')
  })

  it('hides Create when createPath is missing', () => {
    const markup = renderActionBar({ createEnabled: true })

    expect(markup).not.toContain('Create')
  })

  it('hides default Create when actions contains id create', () => {
    const actions: ActionDefinition[] = [
      {
        id: 'create',
        label: 'Add contact',
        type: 'navigate',
        route: '/demo/contacts/new',
      },
    ]
    const markup = renderActionBar({
      createPath: '/demo/contacts/new',
      actions,
    })

    expect(markup).not.toContain('action-bar__btn--primary')
    expect(markup).toContain('Add contact')
    expect(markup).not.toContain('>Create<')
  })

  it('shows Create and Refresh together on the toolbar', () => {
    const markup = renderActionBar({
      createPath: '/demo/contacts/new',
      onRefresh: () => {},
    })

    expect(markup).toContain('Create')
    expect(markup).toContain('Refresh')
    expect(markup.indexOf('Create')).toBeLessThan(markup.indexOf('Refresh'))
  })
})

describe('ActionBar default Delete button', () => {
  it('renders Delete when onDelete is set and deleteEnabled', () => {
    const markup = renderActionBar({ onDelete: () => {} })

    expect(markup).toContain('action-bar__btn--danger')
    expect(markup).toContain('Delete')
  })

  it('hides Delete when deleteEnabled is false', () => {
    const markup = renderActionBar({
      onDelete: () => {},
      deleteEnabled: false,
    })

    expect(markup).not.toContain('Delete')
    expect(markup).not.toContain('action-bar__btn--danger')
  })

  it('hides Delete when onDelete is missing', () => {
    const markup = renderActionBar({ deleteEnabled: true })

    expect(markup).not.toContain('Delete')
  })

  it('hides default Delete when actions contains id delete', () => {
    const actions: ActionDefinition[] = [
      {
        id: 'delete',
        label: 'Remove',
        type: 'custom',
      },
    ]
    const markup = renderActionBar({
      onDelete: () => {},
      actions,
    })

    expect(markup).not.toContain('action-bar__btn--danger')
    expect(markup).toContain('Remove')
    expect(markup).not.toContain('>Delete<')
  })

  it('hides Delete when deleteRequiresSelection and no rows selected', () => {
    const markup = renderActionBar({
      onDelete: () => {},
      deleteRequiresSelection: true,
      selectedCount: 0,
    })

    expect(markup).not.toContain('Delete')
  })

  it('shows Delete when deleteRequiresSelection and at least one row selected', () => {
    const markup = renderActionBar({
      onDelete: () => {},
      deleteRequiresSelection: true,
      selectedCount: 2,
    })

    expect(markup).toContain('Delete')
    expect(markup).toContain('action-bar__btn--danger')
  })

  it('shows Deleting… while deleting', () => {
    const markup = renderActionBar({
      onDelete: () => {},
      deleting: true,
    })

    expect(markup).toContain('Deleting…')
    expect(markup).not.toContain('>Delete<')
  })

  it('shows Delete and Refresh together on the toolbar', () => {
    const markup = renderActionBar({
      onDelete: () => {},
      onRefresh: () => {},
    })

    expect(markup).toContain('Refresh')
    expect(markup).toContain('Delete')
    expect(markup.indexOf('Refresh')).toBeLessThan(markup.indexOf('Delete'))
  })

  it('hides Delete on non-toolbar placement', () => {
    const markup = renderActionBar({
      onDelete: () => {},
      placement: 'header',
    })

    expect(markup).not.toContain('Delete')
  })
})

describe('ActionBar action visibility', () => {
  it('shows actions with visible selected when selectedCount >= 1', () => {
    const actions: ActionDefinition[] = [
      {
        id: 'archive',
        label: 'Archive',
        type: 'custom',
        visible: 'selected',
      },
    ]
    const markup = renderActionBar({ actions, selectedCount: 1 })

    expect(markup).toContain('Archive')
  })

  it('hides actions with visible selected when selectedCount is 0', () => {
    const actions: ActionDefinition[] = [
      {
        id: 'archive',
        label: 'Archive',
        type: 'custom',
        visible: 'selected',
      },
    ]
    const markup = renderActionBar({ actions, selectedCount: 0 })

    expect(markup).not.toContain('Archive')
  })
})

describe('resolveActionApi', () => {
  it('substitutes the single selected id', () => {
    expect(resolveActionApi('/api/calendar/sources/<id>/sync/', [4])).toBe(
      '/api/calendar/sources/4/sync/',
    )
  })

  it('leaves a static url unchanged', () => {
    expect(resolveActionApi('/api/budget/generate/', [])).toBe('/api/budget/generate/')
  })

  it('refuses a record url when the selection is not a single row', () => {
    expect(resolveActionApi('/api/calendar/sources/<id>/sync/', [])).toBeNull()
    expect(resolveActionApi('/api/calendar/sources/<id>/sync/', [4, 5])).toBeNull()
  })
})

describe('ActionBar translations', () => {
  it('renders French labels when locale is fr', async () => {
    const i18n = (await import('@/i18n')).default
    await i18n.changeLanguage('fr')

    const markup = renderActionBar({
      createPath: '/demo/contacts/new',
      onRefresh: () => {},
      onDelete: async () => {},
    })

    expect(markup).toContain('Créer')
    expect(markup).toContain('Actualiser')
    expect(markup).toContain('Supprimer')

    await i18n.changeLanguage('en')
  })
})
