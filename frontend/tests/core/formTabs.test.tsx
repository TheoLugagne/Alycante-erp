// @vitest-environment jsdom

import { act, createElement, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { ModelFormFields, ModelFormPage } from '@/core/ModelFormPage'
import type { FieldMeta } from '@/core/fields/types'
import type { PageDefinition } from '@/core/types'

function charField(name: string, label: string): FieldMeta {
  return {
    name,
    type: 'char',
    string: label,
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: null,
  }
}

const tabbedPage: PageDefinition = {
  page_id: 'project.project.form',
  type: 'form',
  path: '/project/projects/new',
  addon: 'project',
  model: 'project.project',
  name: 'Project',
  fields: ['code', 'name', 'priority', 'tag', 'note', 'milestone', 'due'],
  field_specs: [
    { name: 'code', sequence: 1 },
    { name: 'name' },
    { name: 'priority', pos: 'right', sequence: 20 },
    { name: 'tag', tab: 'tasks', sequence: 1 },
    { name: 'note', tab: 'tasks', sequence: 20 },
    { name: 'milestone', tab: 'milestones', sequence: 1 },
    { name: 'due', tab: 'milestones', sequence: 10 },
  ],
  tabs: [
    { id: 'tasks', label: 'Tasks' },
    { id: 'empty', label: 'Empty' },
    { id: 'milestones', label: 'Milestones' },
  ],
  api_route: '/api/project/projects/<id>/',
  api_prefix: 'project/projects',
}

vi.mock('@/core/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/api')>()
  return {
    ...actual,
    dedupedFetchJson: vi.fn(),
  }
})

vi.mock('@/core/x2manySave', () => ({
  saveNestedX2ManyRecords: vi.fn(async (values: unknown) => values),
}))

vi.mock('@/core/fields/useModelFields', () => {
  const fieldsByName = new Map([
    ['code', charField('code', 'Code')],
    ['name', charField('name', 'Name')],
    ['priority', charField('priority', 'Priority')],
    ['tag', charField('tag', 'Tag')],
    ['note', charField('note', 'Note')],
    ['milestone', charField('milestone', 'Milestone')],
    ['due', charField('due', 'Due')],
  ])
  const formTriggers = { onchange: [], compute: [] }
  return {
    useModelFields: () => ({
      fieldsByName,
      formTriggers,
      loading: false,
      error: null,
    }),
  }
})

vi.mock('@/core/ModelContext', () => ({
  useModel: () => ({ id: 'project.project', name: 'Project' }),
  pageTitle: ({ name }: { name: string }) => name,
  ModelProvider: ({ children }: { children: ReactNode }) => children,
}))

vi.mock('@/core/ModuleContext', () => ({
  useModule: () => ({ name: 'Project' }),
}))

function labelTexts(root: ParentNode): string[] {
  return [...root.querySelectorAll('.model-form__label')].map((node) => node.textContent ?? '')
}

function tabLabels(root: ParentNode): string[] {
  return [...root.querySelectorAll('[role="tab"]')].map((node) => node.textContent ?? '')
}

async function renderPage(children?: ReactNode) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: ['/project/projects/new'] },
        createElement(
          Routes,
          null,
          createElement(Route, {
            path: '/project/projects/new',
            element: children
              ? createElement(ModelFormPage, { page: tabbedPage }, children)
              : createElement(ModelFormPage, { page: tabbedPage }),
          }),
        ),
      ),
    )
  })

  return {
    container,
    unmount: () => {
      root.unmount()
      container.remove()
    },
  }
}

describe('form tabs', () => {
  it('keeps header fields above the tab bar and packs the selected panel', async () => {
    const { container, unmount } = await renderPage()

    const header = container.querySelector('.model-form__fields:not([role="tabpanel"])')
    const tablist = container.querySelector('[role="tablist"]')
    const actions = container.querySelector('.form-actions')
    const panel = container.querySelector('[role="tabpanel"]')

    expect(header).not.toBeNull()
    expect(tablist).not.toBeNull()
    expect(panel).not.toBeNull()
    expect(header?.compareDocumentPosition(tablist as Node) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(tablist?.compareDocumentPosition(actions as Node) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

    expect(labelTexts(header as ParentNode)).toEqual(['Code', 'Name', 'Priority'])
    expect(tabLabels(container)).toEqual(['Tasks', 'Milestones'])
    expect(container.querySelector('[role="tab"][aria-selected="true"]')?.textContent).toBe('Tasks')

    const panelRows = [...(panel?.querySelectorAll('.model-form__row') ?? [])]
    expect(panelRows.map((row) => row.className)).toEqual([
      'model-form__row model-form__row--left',
      'model-form__row model-form__row--right',
    ])
    expect(labelTexts(panel as ParentNode)).toEqual(['Tag', 'Note'])
    expect(labelTexts(panel as ParentNode)).not.toContain('Milestone')

    const milestones = [...container.querySelectorAll('[role="tab"]')].find(
      (tab) => tab.textContent === 'Milestones',
    ) as HTMLButtonElement

    await act(async () => {
      milestones.click()
    })

    const nextPanel = container.querySelector('[role="tabpanel"]')
    expect(container.querySelector('[role="tab"][aria-selected="true"]')?.textContent).toBe(
      'Milestones',
    )
    expect(labelTexts(nextPanel as ParentNode)).toEqual(['Milestone', 'Due'])
    expect(labelTexts(header as ParentNode)).toEqual(['Code', 'Name', 'Priority'])

    unmount()
  })

  it('tabs and sorts only the fields named by the caller', async () => {
    const { container, unmount } = await renderPage(
      createElement(ModelFormFields, { names: ['name', 'milestone', 'due'] }),
    )

    const header = container.querySelector('.model-form__fields:not([role="tabpanel"])')
    const panel = container.querySelector('[role="tabpanel"]')

    expect(labelTexts(header as ParentNode)).toEqual(['Name'])
    expect(tabLabels(container)).toEqual(['Milestones'])
    expect(labelTexts(panel as ParentNode)).toEqual(['Milestone', 'Due'])
    expect(
      [...(panel?.querySelectorAll('.model-form__row') ?? [])].map((row) =>
        row.classList.contains('model-form__row--left') ? 'left' : 'right',
      ),
    ).toEqual(['left', 'right'])

    unmount()
  })
})
