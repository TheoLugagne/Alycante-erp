// @vitest-environment jsdom

import { createElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

vi.mock('@/core/components/Modal', () => ({
  Modal: ({
    title,
    children,
    footer,
  }: {
    title: string
    children: ReactNode
    footer?: ReactNode
  }) =>
    createElement('div', { 'data-testid': 'modal' }, title, children, footer),
}))

import { TemplatePicker } from '@addons/workspace/TemplatePicker'

describe('TemplatePicker', () => {
  it('renders blank page and template options with default selected', () => {
    const markup = renderToStaticMarkup(
      createElement(TemplatePicker, {
        templates: [
          { id: 4, name: 'Meeting notes', description: 'Agenda', is_default: true },
          { id: 5, name: 'Brief', description: null, is_default: false },
        ],
        onSelect: () => {},
        onClose: () => {},
      }),
    )

    expect(markup).toContain('Blank page')
    expect(markup).toContain('Meeting notes')
    expect(markup).toContain('Brief')
    expect(markup).toContain('template-picker__option--selected')
  })
})
