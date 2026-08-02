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
  it('renders registered templates with the default selected', () => {
    const markup = renderToStaticMarkup(
      createElement(TemplatePicker, {
        templates: [
          { id: 1, name: 'Blank page', description: 'Empty markdown page', is_default: true, is_global: true },
          { id: 4, name: 'Meeting notes', description: 'Agenda', is_default: false, is_global: false },
        ],
        onSelect: () => {},
        onClose: () => {},
      }),
    )

    expect(markup).toContain('Blank page')
    expect(markup).toContain('Meeting notes')
    expect(markup).toContain('template-picker__option--selected')
    expect(markup).not.toContain('Choose a blank page')
  })
})
