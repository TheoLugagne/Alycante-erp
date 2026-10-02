import { describe, expect, it } from 'vitest'
import {
  layoutFormFields,
  layoutFormRegions,
  type FormFieldLayoutInput,
  type FormRegionInput,
} from '@/core/formLayout'

function columns(fields: FormFieldLayoutInput[]) {
  return layoutFormFields(fields).map((field) => ({
    name: field.name,
    column: field.column,
    row: field.row,
  }))
}

describe('layoutFormFields', () => {
  it('pairs automatic fields left then right', () => {
    expect(columns([{ name: 'name' }, { name: 'priority' }, { name: 'start_date' }])).toEqual([
      { name: 'name', column: 'left', row: 1 },
      { name: 'priority', column: 'right', row: 1 },
      { name: 'start_date', column: 'left', row: 2 },
    ])
  })

  it('places explicit left and right on the same row', () => {
    expect(
      columns([
        { name: 'name', pos: 'left' },
        { name: 'priority', pos: 'right' },
      ]),
    ).toEqual([
      { name: 'name', column: 'left', row: 1 },
      { name: 'priority', column: 'right', row: 1 },
    ])
  })

  it('does not backfill a hole left by an explicit right', () => {
    expect(columns([{ name: 'priority', pos: 'right' }, { name: 'start_date' }])).toEqual([
      { name: 'priority', column: 'right', row: 1 },
      { name: 'start_date', column: 'left', row: 2 },
    ])
  })

  it('closes the current row for a full field', () => {
    expect(
      columns([
        { name: 'name', pos: 'left' },
        { name: 'description', pos: 'full' },
        { name: 'start_date' },
      ]),
    ).toEqual([
      { name: 'name', column: 'left', row: 1 },
      { name: 'description', column: 'full', row: 2 },
      { name: 'start_date', column: 'left', row: 3 },
    ])
  })

  it('forces relational list widgets to span both columns', () => {
    expect(
      columns([
        { name: 'name' },
        { name: 'task_ids', pos: 'left', fieldType: 'one2many', widget: 'one2many_list' },
        { name: 'member_ids', fieldType: 'many2many', widget: 'many2many_list' },
        { name: 'note' },
      ]),
    ).toEqual([
      { name: 'name', column: 'left', row: 1 },
      { name: 'task_ids', column: 'full', row: 2 },
      { name: 'member_ids', column: 'full', row: 3 },
      { name: 'note', column: 'left', row: 4 },
    ])
  })

  it('keeps badge widgets in a column', () => {
    expect(
      columns([
        { name: 'tag_ids', fieldType: 'many2many' },
        { name: 'label_ids', pos: 'right', fieldType: 'one2many', widget: 'one2many_badge' },
      ]),
    ).toEqual([
      { name: 'tag_ids', column: 'left', row: 1 },
      { name: 'label_ids', column: 'right', row: 1 },
    ])
  })

  it('spans a default one2many and leaves a default many2many in flow', () => {
    expect(
      columns([
        { name: 'line_ids', fieldType: 'one2many' },
        { name: 'category_ids', fieldType: 'many2many', widget: 'many2many_badge' },
        { name: 'owner_id', fieldType: 'many2one' },
      ]),
    ).toEqual([
      { name: 'line_ids', column: 'full', row: 1 },
      { name: 'category_ids', column: 'left', row: 2 },
      { name: 'owner_id', column: 'right', row: 2 },
    ])
  })
})

const TABS = [
  { id: 'tasks' },
  { id: 'empty' },
  { id: 'milestones' },
]

function regions(
  fields: FormRegionInput[],
  tabs: readonly { id: string; sequence?: number }[] = TABS,
) {
  const laidOut = layoutFormRegions(fields, tabs)
  return {
    header: laidOut.header.map((field) => ({
      name: field.name,
      column: field.column,
      row: field.row,
    })),
    tabs: laidOut.tabs.map((tab) => ({
      id: tab.id,
      fields: tab.fields.map((field) => ({
        name: field.name,
        column: field.column,
        row: field.row,
      })),
    })),
  }
}

describe('layoutFormRegions', () => {
  it('sorts a region by sequence, then declaration order, before packing', () => {
    expect(
      regions(
        [
          { name: 'priority', sequence: 20 },
          { name: 'later', sequence: 10 },
          { name: 'name', sequence: 1 },
          { name: 'earlier' },
        ],
        [],
      ),
    ).toEqual({
      header: [
        { name: 'name', column: 'left', row: 1 },
        { name: 'later', column: 'right', row: 1 },
        { name: 'earlier', column: 'left', row: 2 },
        { name: 'priority', column: 'right', row: 2 },
      ],
      tabs: [],
    })
  })

  it('keeps header order independent of the same sequence in another tab', () => {
    expect(
      regions([
        { name: 'name' },
        { name: 'priority', pos: 'right', sequence: 20 },
        { name: 'task_ids', fieldType: 'one2many', widget: 'one2many_list', tab: 'tasks', sequence: 10 },
        { name: 'tag_ids', fieldType: 'many2many', widget: 'many2many_badge', tab: 'tasks', sequence: 1 },
        { name: 'milestone_ids', fieldType: 'one2many', widget: 'one2many_list', tab: 'milestones', sequence: 1 },
      ]),
    ).toEqual({
      header: [
        { name: 'name', column: 'left', row: 1 },
        { name: 'priority', column: 'right', row: 1 },
      ],
      tabs: [
        {
          id: 'tasks',
          fields: [
            { name: 'tag_ids', column: 'left', row: 1 },
            { name: 'task_ids', column: 'full', row: 2 },
          ],
        },
        {
          id: 'milestones',
          fields: [{ name: 'milestone_ids', column: 'full', row: 1 }],
        },
      ],
    })
  })

  it('orders tabs by sequence and keeps declaration order when sequence ties', () => {
    expect(
      regions(
        [
          { name: 'task', tab: 'tasks' },
          { name: 'note', tab: 'notes' },
          { name: 'extra', tab: 'later' },
          { name: 'milestone', tab: 'milestones' },
        ],
        [
          { id: 'milestones', sequence: 20 },
          { id: 'notes' },
          { id: 'tasks', sequence: 5 },
          { id: 'later', sequence: 10 },
        ],
      ).tabs.map((tab) => tab.id),
    ).toEqual(['tasks', 'notes', 'later', 'milestones'])
  })

  it('omits a declared tab that has no fields and packs each panel on its own', () => {
    expect(
      regions([
        { name: 'tag', tab: 'tasks' },
        { name: 'note', tab: 'tasks' },
        { name: 'milestone', tab: 'milestones' },
        { name: 'due', tab: 'milestones', pos: 'right', sequence: 1 },
      ]),
    ).toEqual({
      header: [],
      tabs: [
        {
          id: 'tasks',
          fields: [
            { name: 'tag', column: 'left', row: 1 },
            { name: 'note', column: 'right', row: 1 },
          ],
        },
        {
          id: 'milestones',
          fields: [
            { name: 'due', column: 'right', row: 1 },
            { name: 'milestone', column: 'left', row: 2 },
          ],
        },
      ],
    })
  })
})
