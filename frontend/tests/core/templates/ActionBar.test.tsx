import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ActionBar } from '@/core/templates/ActionBar'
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
