import { describe, expect, it } from 'vitest'
import {
  searchValueDomain,
  statusChipLabel,
  statusIdsFromDomain,
  statusPickerValue,
} from '@/core/search/searchValueDomain'

describe('searchValueDomain', () => {
  it('limits a status filter to the model being listed', () => {
    expect(
      searchValueDomain(
        { model: 'project.task' },
        { name: 'status_id', related_model: 'project.status' },
      ),
    ).toEqual([['target_slug', '=', 'project.task']])
  })

  it('uses another model when the list is not tasks', () => {
    expect(
      searchValueDomain(
        { model: 'project.milestone' },
        { name: 'status_id', related_model: 'project.status' },
      ),
    ).toEqual([['target_slug', '=', 'project.milestone']])
  })

  it('leaves unrelated fields to their field domain', () => {
    expect(
      searchValueDomain(
        {
          model: 'project.task',
          field_specs: [{ name: 'tag_ids', domain: [['project_ids', '=', 3]] }],
        },
        { name: 'tag_ids', related_model: 'project.tag' },
      ),
    ).toEqual([['project_ids', '=', 3]])
    expect(
      searchValueDomain({ model: 'project.task' }, { name: 'name', related_model: null }),
    ).toBeUndefined()
  })
})

describe('status display names', () => {
  const names = new Map([[4, 'In progress']])

  it('shows the status name in the filter value and chip', () => {
    expect(statusPickerValue(4, names)).toEqual({ id: 4, display_name: 'In progress' })
    expect(statusChipLabel(4, names)).toBe('In progress')
  })

  it('leaves other values unchanged when no status name is known', () => {
    expect(statusPickerValue(9, names)).toBe(9)
    expect(statusChipLabel({ id: 2, display_name: 'Project' }, names)).toBeNull()
  })

  it('collects only status ids from the domain', () => {
    expect(
      statusIdsFromDomain(
        [
          ['status_id', '=', 4],
          ['project_id', '=', 8],
        ],
        (fieldName) => fieldName === 'status_id',
      ),
    ).toEqual([4])
  })
})