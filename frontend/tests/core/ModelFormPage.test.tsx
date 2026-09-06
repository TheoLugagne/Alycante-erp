// @vitest-environment jsdom

import { act, createElement, Fragment, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ModelFormPage } from '@/core/ModelFormPage'
import { clearPendingPickerRestore } from '@/core/formValues'
import type { FieldMeta } from '@/core/fields/types'
import type { ModelRecord, PageDefinition } from '@/core/types'

const dedupedFetchJsonMock = vi.fn()
const fetchMock = vi.fn()

function charField(name: string): FieldMeta {
  return {
    name,
    type: 'char',
    string: name,
    required: false,
    readonly: false,
    store: true,
    related_model: null,
    selection: null,
  }
}

function many2oneField(name: string): FieldMeta {
  return {
    name,
    type: 'many2one',
    string: name,
    required: false,
    readonly: false,
    store: true,
    related_model: 'project.status',
    selection: null,
  }
}

const projectPage: PageDefinition = {
  page_id: 'project.project.form',
  type: 'form',
  path: '/project/projects/:id',
  addon: 'project',
  model: 'project.project',
  name: 'Project',
  fields: ['name', 'status_id'],
  api_route: '/api/project/projects/<id>/',
  api_prefix: 'project.projects',
}

const statusCreatePage: PageDefinition = {
  page_id: 'project.status.create',
  type: 'form',
  path: '/project/status/new',
  addon: 'project',
  model: 'project.status',
  name: 'Status',
  fields: ['name'],
  api_route: '/api/project/status/<id>/',
  api_prefix: 'project.status',
}

vi.mock('@/core/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/api')>()
  return {
    ...actual,
    dedupedFetchJson: (...args: unknown[]) => dedupedFetchJsonMock(...args),
  }
})

vi.mock('@/core/x2manySave', () => ({
  saveNestedX2ManyRecords: vi.fn(async (values: unknown) => values),
}))

vi.mock('@/core/fields/useModelFields', () => ({
  useModelFields: (modelName: string | undefined) => {
    if (modelName === 'project.project') {
      return {
        fieldsByName: new Map([
          ['name', charField('name')],
          ['status_id', many2oneField('status_id')],
        ]),
        formTriggers: { onchange: [], compute: [] },
        loading: false,
        error: null,
      }
    }
    if (modelName === 'project.status') {
      return {
        fieldsByName: new Map([['name', charField('name')]]),
        formTriggers: { onchange: [], compute: [] },
        loading: false,
        error: null,
      }
    }
    return {
      fieldsByName: new Map(),
      formTriggers: { onchange: [], compute: [] },
      loading: false,
      error: null,
    }
  },
}))

vi.mock('@/core/ModelContext', () => ({
  useModel: () => ({ id: 'project.project', name: 'Project' }),
  pageTitle: ({ name }: { name: string }) => name,
  ModelProvider: ({ children }: { children: React.ReactNode }) => children,
}))

vi.mock('@/core/ModuleContext', () => ({
  useModule: () => ({ name: 'Project' }),
}))

vi.mock('@/core/PagePathsContext', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/PagePathsContext')>()
  return {
    ...actual,
    detailUrlForRecord: (path: string, id: string | number) =>
      path.replace(':id', String(id)),
  }
})

function LocationProbe({
  onChange,
}: {
  onChange: (location: ReturnType<typeof useLocation>) => void
}) {
  const location = useLocation()
  useEffect(() => {
    onChange(location)
  }, [location, onChange])
  return null
}

async function renderFormPage(options: {
  page: PageDefinition
  path: string
  state?: unknown
  stayOnPage?: boolean
  afterSave?: (saved: ModelRecord) => void
  onLocationChange?: (location: ReturnType<typeof useLocation>) => void
  extraRoutes?: PageDefinition[]
}) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  const routes = [options.page, ...(options.extraRoutes ?? [])]

  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        {
          initialEntries: [{ pathname: options.path, state: options.state ?? null }],
        },
        createElement(
          Fragment,
          null,
          options.onLocationChange
            ? createElement(LocationProbe, { onChange: options.onLocationChange })
            : null,
          createElement(
            Routes,
            null,
            ...routes.map((page) =>
              createElement(Route, {
                key: page.page_id,
                path: page.path,
                element: createElement(ModelFormPage, {
                  page,
                  stayOnPage: options.stayOnPage,
                  afterSave: options.afterSave,
                }),
              }),
            ),
          ),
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

describe('ModelFormPage picker return flow', () => {
  beforeEach(() => {
    dedupedFetchJsonMock.mockReset()
    fetchMock.mockReset()
    clearPendingPickerRestore()
    vi.stubGlobal('fetch', fetchMock)
  })

  it('restores parent draft without refetch and applies picker selection', async () => {
    let latestLocation: ReturnType<typeof useLocation> | null = null

    const { container, unmount } = await renderFormPage({
      page: projectPage,
      path: '/project/projects/3',
      state: {
        parentFormDraft: { name: 'Draft project', status_id: null },
        pickerSelection: {
          fieldName: 'status_id',
          value: { id: 5, display_name: 'Done' },
        },
      },
      onLocationChange: (location) => {
        latestLocation = location
      },
    })

    await act(async () => {
      await Promise.resolve()
    })

    expect(dedupedFetchJsonMock).not.toHaveBeenCalled()

    const nameInput = container.querySelector('.field-input--char') as HTMLInputElement
    expect(nameInput?.value).toBe('Draft project')
    expect(container.textContent).toContain('Done')
    expect(latestLocation?.state).toEqual({})

    unmount()
  })

  it('navigates back with draft and picker selection after create save', async () => {
    let latestLocation: ReturnType<typeof useLocation> | null = null

    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 9, name: 'New Status', display_name: 'New Status' }),
    })

    const { container, unmount } = await renderFormPage({
      page: statusCreatePage,
      path: '/project/status/new',
      state: {
        returnTo: '/project/projects/3',
        pickerReturn: { fieldName: 'status_id' },
        parentFormDraft: { name: 'Draft project' },
      },
      onLocationChange: (location) => {
        latestLocation = location
      },
    })

    await act(async () => {
      await Promise.resolve()
    })

    const saveButton = container.querySelector(
      '.form-actions__btn--primary',
    ) as HTMLButtonElement

    await act(async () => {
      saveButton.click()
      await Promise.resolve()
    })

    expect(latestLocation?.pathname).toBe('/project/projects/3')
    expect(latestLocation?.state).toEqual({
      parentFormDraft: { name: 'Draft project' },
      pickerSelection: {
        fieldName: 'status_id',
        value: { id: 9, display_name: 'New Status' },
      },
    })

    unmount()
  })

  it('navigates back with draft only when create is cancelled', async () => {
    let latestLocation: ReturnType<typeof useLocation> | null = null

    const { container, unmount } = await renderFormPage({
      page: statusCreatePage,
      path: '/project/status/new',
      state: {
        returnTo: '/project/projects/3',
        pickerReturn: { fieldName: 'status_id' },
        parentFormDraft: { name: 'Draft project' },
      },
      onLocationChange: (location) => {
        latestLocation = location
      },
    })

    await act(async () => {
      await Promise.resolve()
    })

    const cancelButton = container.querySelector(
      '.form-actions__btn--secondary',
    ) as HTMLButtonElement

    await act(async () => {
      cancelButton.click()
    })

    expect(latestLocation?.pathname).toBe('/project/projects/3')
    expect(latestLocation?.state).toEqual({
      parentFormDraft: { name: 'Draft project' },
    })

    unmount()
  })

  it('keeps picker selection when router state is cleared before remount', async () => {
    const restoreState = {
      parentFormDraft: { name: 'Draft project', status_id: null },
      pickerSelection: {
        fieldName: 'status_id',
        value: { id: 5, display_name: 'Done' },
      },
    }

    const first = await renderFormPage({
      page: projectPage,
      path: '/project/projects/3',
      state: restoreState,
    })

    await act(async () => {
      await Promise.resolve()
    })

    first.unmount()

    dedupedFetchJsonMock.mockReset()

    const second = await renderFormPage({
      page: projectPage,
      path: '/project/projects/3',
      state: {},
    })

    await act(async () => {
      await Promise.resolve()
    })

    expect(dedupedFetchJsonMock).not.toHaveBeenCalled()
    expect(second.container.textContent).toContain('Done')

    second.unmount()
  })

  it('navigates to the record form after create save', async () => {
    let latestLocation: ReturnType<typeof useLocation> | null = null

    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 9, name: 'New Project' }),
    })
    dedupedFetchJsonMock.mockResolvedValue({ id: 9, name: 'New Project' })

    const { container, unmount } = await renderFormPage({
      page: projectPage,
      path: '/project/projects/new',
      onLocationChange: (location) => {
        latestLocation = location
      },
    })

    await act(async () => {
      await Promise.resolve()
    })

    const saveButton = container.querySelector(
      '.form-actions__btn--primary',
    ) as HTMLButtonElement

    await act(async () => {
      saveButton.click()
      await Promise.resolve()
    })

    expect(latestLocation?.pathname).toBe('/project/projects/9')

    unmount()
  })

  it('clears saving state after create when staying on the page', async () => {
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 9, name: 'New Status', display_name: 'New Status' }),
    })

    const { container, unmount } = await renderFormPage({
      page: statusCreatePage,
      path: '/project/status/new',
      stayOnPage: true,
    })

    await act(async () => {
      await Promise.resolve()
    })

    const saveButton = container.querySelector(
      '.form-actions__btn--primary',
    ) as HTMLButtonElement

    await act(async () => {
      saveButton.click()
      await Promise.resolve()
    })

    expect(saveButton.disabled).toBe(false)

    unmount()
  })

  it('navigates to the record form after create even when afterSave is set', async () => {
    let latestLocation: ReturnType<typeof useLocation> | null = null
    const afterSave = vi.fn()

    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ id: 9, name: 'New Project' }),
    })
    dedupedFetchJsonMock.mockResolvedValue({ id: 9, name: 'New Project' })

    const { container, unmount } = await renderFormPage({
      page: projectPage,
      path: '/project/projects/new',
      afterSave,
      onLocationChange: (location) => {
        latestLocation = location
      },
    })

    await act(async () => {
      await Promise.resolve()
    })

    const saveButton = container.querySelector(
      '.form-actions__btn--primary',
    ) as HTMLButtonElement

    await act(async () => {
      saveButton.click()
      await Promise.resolve()
    })

    expect(afterSave).toHaveBeenCalled()
    expect(latestLocation?.pathname).toBe('/project/projects/9')

    unmount()
  })
})
