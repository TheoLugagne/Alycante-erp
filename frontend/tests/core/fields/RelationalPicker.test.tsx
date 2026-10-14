// @vitest-environment jsdom

import { act, createElement } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { RelationalPicker } from '@/core/fields/relational/RelationalPicker'
import type { SearchProps } from '@/core/search/Search'
import type { FieldSpec, PageDefinition } from '@/core/types'

const searchCalls: SearchProps[] = []
const createModalCalls: Array<Record<string, unknown>> = []
const navigateMock = vi.fn()
const setFieldValueMock = vi.fn()

const statusCreatePage: PageDefinition = {
  page_id: 'project.status.create',
  type: 'form',
  path: '/project/status/new',
  addon: 'project',
  model: 'project.status',
  name: 'Status',
  fields: ['name'],
}

const milestoneCreatePage: PageDefinition = {
  page_id: 'project.milestone.create',
  type: 'form',
  path: '/project/milestones/new',
  addon: 'project',
  model: 'project.milestone',
  name: 'Milestone',
  fields: ['name'],
}

const statusFieldSpec = {
  name: 'status_id',
  options: {
    edit: 'readonly',
    no_create: false,
    create_in_modal: true,
  },
} satisfies FieldSpec

vi.mock('@/core/ModelFormPage', () => ({
  useOptionalModelFormContext: () => ({
    page: { model: 'project.project' },
    values: {
      id: 3,
      name: 'Project',
      project_id: 1,
      task_ids: { ids: [], count: 1, records: [{ id: -1, name: 'Task draft' }] },
    },
    getDraftValues: () => ({
      id: 3,
      name: 'Project',
      project_id: 1,
      task_ids: { ids: [], count: 1, records: [{ id: -1, name: 'Task draft' }] },
    }),
    setFieldValue: (...args: unknown[]) => setFieldValueMock(...args),
  }),
}))

vi.mock('@/core/PagePathsContext', () => ({
  useCreatePathForModel: (model: string | null | undefined) => {
    if (model === 'project.status') return '/project/status/new'
    if (model === 'project.milestone') return '/project/milestones/new'
    return undefined
  },
  useCreatePageForModel: (model: string | null | undefined) => {
    if (model === 'project.status') return statusCreatePage
    if (model === 'project.milestone') return milestoneCreatePage
    return undefined
  },
}))

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>()
  return {
    ...actual,
    useNavigate: () => navigateMock,
  }
})

vi.mock('@/core/search/Search', () => ({
  Search: (props: SearchProps) => {
    searchCalls.push(props)
    return createElement('div', { 'data-testid': 'search-modal' })
  },
}))

vi.mock('@/core/fields/relational/RelationalCreateModal', () => ({
  RelationalCreateModal: (props: Record<string, unknown>) => {
    createModalCalls.push(props)
    return createElement('div', { 'data-testid': 'create-modal' })
  },
}))

function LocationProbe({ onChange }: { onChange: (pathname: string) => void }) {
  const location = useLocation()
  onChange(`${location.pathname}${location.search}`)
  return null
}

async function openPicker(props: {
  relatedModel: string
  noCreate?: boolean
  createInModal?: boolean
  fieldName?: string
  commitToForm?: boolean
  pickerTarget?: {
    fieldName: string
    nestedFieldName?: string
    x2ManyRecordId?: number
  }
  initialPath?: string
  onChange?: ReturnType<typeof vi.fn>
}) {
  searchCalls.length = 0
  createModalCalls.length = 0
  navigateMock.mockClear()

  const onChange = props.onChange ?? vi.fn()

  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)
  let currentPath = props.initialPath ?? '/projects/3'

  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: [currentPath] },
        createElement(LocationProbe, {
          onChange: (path) => {
            currentPath = path
          },
        }),
        createElement(RelationalPicker, {
          relatedModel: props.relatedModel,
          value: null,
          onChange,
          noCreate: props.noCreate,
          createInModal: props.createInModal,
          fieldName: props.fieldName,
          commitToForm: props.commitToForm,
          pickerTarget: props.pickerTarget,
        }),
      ),
    )
  })

  const trigger = container.querySelector('.field-relational-picker__trigger') as HTMLButtonElement
  await act(async () => {
    trigger.click()
  })

  const searchProps = searchCalls.at(-1)

  if (searchProps?.onCreateNew) {
    await act(async () => {
      searchProps.onCreateNew?.()
    })
  }

  root.unmount()
  container.remove()

  return { searchProps, currentPath, onChange }
}

describe('FieldSpec.options', () => {
  it('accepts relational picker create options', () => {
    expect(statusFieldSpec.options?.create_in_modal).toBe(true)
    expect(statusFieldSpec.options?.no_create).toBe(false)
  })
})

describe('RelationalPicker', () => {
  beforeEach(() => {
    setFieldValueMock.mockReset()
  })

  it('passes onCreateNew when create path exists and no_create is false', async () => {
    const { searchProps } = await openPicker({ relatedModel: 'project.status' })

    expect(searchProps?.onCreateNew).toBeTypeOf('function')
  })

  it('opens create modal by default when create is clicked', async () => {
    await openPicker({
      relatedModel: 'project.status',
      fieldName: 'status_id',
      initialPath: '/projects/3?tab=details',
    })

    expect(createModalCalls).toHaveLength(1)
    expect(createModalCalls[0]?.page).toBe(statusCreatePage)
    expect(createModalCalls[0]?.title).toBe('Status')
    expect(createModalCalls[0]?.createPath).toBe('/project/status/new')
    expect(createModalCalls[0]?.returnContext).toEqual({
      returnTo: '/projects/3?tab=details',
      pickerReturn: { fieldName: 'status_id' },
      parentFormDraft: {
        id: 3,
        name: 'Project',
        project_id: 1,
        task_ids: { ids: [], count: 1, records: [{ id: -1, name: 'Task draft' }] },
      },
    })
    expect(navigateMock).not.toHaveBeenCalled()
  })

  it('updates the scoped field when the create modal saves a record', async () => {
    const onChange = vi.fn()

    await openPicker({ relatedModel: 'project.status', fieldName: 'status_id', onChange })

    const onCreated = createModalCalls[0]?.onCreated as (record: { id: number; display_name: string }) => void
    onCreated({ id: 9, display_name: 'Blocked' })

    expect(setFieldValueMock).toHaveBeenCalledWith('status_id', { id: 9, display_name: 'Blocked' })
    expect(onChange).not.toHaveBeenCalled()
  })

  it('applies a search-filter selection through onChange while a form is open', async () => {
    const onChange = vi.fn()
    const { searchProps } = await openPicker({
      relatedModel: 'project.status',
      fieldName: 'status_id',
      commitToForm: false,
      onChange,
    })

    searchProps?.onSelect([{ id: 9, display_name: 'Done' }])

    expect(onChange).toHaveBeenCalledWith({ id: 9, display_name: 'Done' })
    expect(setFieldValueMock).not.toHaveBeenCalled()
  })

  it('updates nested x2many rows when the create modal saves a record', async () => {
    await openPicker({
      relatedModel: 'project.milestone',
      fieldName: 'milestone_id',
      pickerTarget: {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
      },
    })

    const onCreated = createModalCalls[0]?.onCreated as (record: { id: number; display_name: string }) => void
    onCreated({ id: 8, display_name: 'Sprint 1' })

    expect(setFieldValueMock).toHaveBeenCalledWith('task_ids', {
      ids: [],
      count: 1,
      records: [
        {
          id: -1,
          name: 'Task draft',
          milestone_id: { id: 8, display_name: 'Sprint 1' },
        },
      ],
    })
  })

  it('prefills milestone project_id when creating from a project form', async () => {
    await openPicker({
      relatedModel: 'project.milestone',
      fieldName: 'milestone_id',
      pickerTarget: {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
      },
    })

    expect(createModalCalls[0]?.initialValues).toEqual({
      project_id: { id: 3, display_name: 'Project' },
    })
  })

  it('passes nested picker target for x2many row fields', async () => {
    await openPicker({
      relatedModel: 'project.milestone',
      fieldName: 'milestone_id',
      pickerTarget: {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
      },
      initialPath: '/project/projects/3',
    })

    expect(createModalCalls[0]?.returnContext).toMatchObject({
      returnTo: '/project/projects/3',
      pickerReturn: {
        fieldName: 'task_ids',
        nestedFieldName: 'milestone_id',
        x2ManyRecordId: -1,
      },
    })
  })

  it('navigates with return context when createInModal is false', async () => {
    await openPicker({
      relatedModel: 'project.status',
      createInModal: false,
      fieldName: 'status_id',
      initialPath: '/projects/3?tab=details',
    })

    expect(createModalCalls).toHaveLength(0)
    expect(navigateMock).toHaveBeenCalledWith('/project/status/new', {
      state: {
        returnTo: '/projects/3?tab=details',
        pickerReturn: { fieldName: 'status_id' },
        parentFormDraft: {
          id: 3,
          name: 'Project',
          project_id: 1,
          task_ids: { ids: [], count: 1, records: [{ id: -1, name: 'Task draft' }] },
        },
      },
    })
  })

  it('omits onCreateNew when no_create is true', async () => {
    const { searchProps } = await openPicker({ relatedModel: 'project.status', noCreate: true })

    expect(searchProps?.onCreateNew).toBeUndefined()
  })

  it('omits onCreateNew when related model has no create path', async () => {
    const { searchProps } = await openPicker({ relatedModel: 'unknown.model' })

    expect(searchProps?.onCreateNew).toBeUndefined()
  })
})
