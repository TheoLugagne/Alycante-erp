// @vitest-environment jsdom

import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { PropertyPanel, propertyBadges } from '@/core/components/PropertyPanel'
import type { PropertyEntry } from '@/core/components/PropertyPanel/types'

const sampleProperties: PropertyEntry[] = [
  {
    definition: {
      id: 1,
      name: 'Status',
      property_type: 'text',
      options: null,
      sequence: 10,
    },
    value: 'Draft',
  },
  {
    definition: {
      id: 2,
      name: 'Priority',
      property_type: 'select',
      options: [
        { value: 'low', label: 'Low' },
        { value: 'high', label: 'High' },
      ],
      sequence: 20,
    },
    value: 'high',
  },
  {
    definition: {
      id: 3,
      name: 'Approved',
      property_type: 'checkbox',
      options: null,
      sequence: 30,
    },
    value: true,
  },
]

describe('PropertyPanel', () => {
  it('renders property fields sorted by sequence', () => {
    const markup = renderToStaticMarkup(
      createElement(PropertyPanel, {
        properties: sampleProperties,
        title: 'Properties',
      }),
    )

    expect(markup.indexOf('Status')).toBeLessThan(markup.indexOf('Priority'))
    expect(markup.indexOf('Priority')).toBeLessThan(markup.indexOf('Approved'))
    expect(markup).toContain('property-panel__input')
    expect(markup).toContain('property-panel__checkbox')
  })

  it('hides body when collapsed', () => {
    const markup = renderToStaticMarkup(
      createElement(PropertyPanel, {
        properties: sampleProperties,
        collapsed: true,
      }),
    )

    expect(markup).not.toContain('property-panel__body')
  })
})

describe('propertyBadges', () => {
  it('builds labels for non-empty values', () => {
    expect(propertyBadges(sampleProperties)).toEqual([
      { id: '1', label: 'Status: Draft' },
      { id: '2', label: 'Priority: high' },
      { id: '3', label: 'Approved: Yes' },
    ])
  })
})
