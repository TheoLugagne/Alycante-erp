import { describe, expect, it } from 'vitest'

import {
  calendarMovePatch,
  civilKey,
  combineDomains,
  groupSpansByDay,
  layoutTimedLanes,
  monthGrid,
  occurrencesApiRoute,
  overlapDomain,
  spanFromRecord,
  spansOnDay,
  startOfWeek,
  weekDays,
  windowBoundsIso,
  windowForMode,
} from '@/core/calendarUtils'
import { enrichPageDefinition } from '@/core/pageMeta'
import type { ModelRecord, PageDefinition } from '@/core/types'
import { collectionViewModeFromSearch } from '@/core/viewMode'
import { detailApiRouteForPage } from '@/core/formValues'

describe('calendar page routing', () => {
  it('enriches calendar page definitions with the collection api route', () => {
    const page = enrichPageDefinition(
      {
        id: 'calendar.event.calendar',
        type: 'calendar',
        model: 'calendar.event',
        path: '/calendar',
        calendar: {
          dateStart: 'date_start',
          dateStop: 'date_stop',
          titleField: 'name',
          colorField: 'event_type_id',
          allDayField: 'all_day',
        },
      },
      'calendar',
      'EventCalendar',
    )

    expect(page.api_route).toBe('/api/calendar/events/')
    expect(page.calendar?.dateStart).toBe('date_start')
    expect(page.calendar?.colorField).toBe('event_type_id')
  })

  it('derives the detail route from api_prefix for calendar pages', () => {
    const page: PageDefinition = {
      page_id: 'calendar.event.calendar',
      addon: 'calendar',
      type: 'calendar',
      path: '/calendar',
      model: 'calendar.event',
      api_prefix: 'calendar/events',
      api_route: '/api/calendar/events/',
    }

    expect(detailApiRouteForPage(page)).toBe('/api/calendar/events/<id>/')
  })
})

describe('collectionViewModeFromSearch', () => {
  it('selects calendar when the page declares it', () => {
    const params = new URLSearchParams('view=calendar')
    expect(
      collectionViewModeFromSearch(params, { kanban: true, calendar: true }),
    ).toBe('calendar')
  })

  it('ignores calendar when the page has no calendar config', () => {
    const params = new URLSearchParams('view=calendar')
    expect(
      collectionViewModeFromSearch(params, { kanban: true, calendar: false }),
    ).toBe('list')
  })

  it('keeps kanban selection beside calendar', () => {
    const params = new URLSearchParams('view=kanban')
    expect(
      collectionViewModeFromSearch(params, { kanban: true, calendar: true }),
    ).toBe('kanban')
  })

  it('returns list when the view param is absent', () => {
    expect(
      collectionViewModeFromSearch(new URLSearchParams(), {
        kanban: false,
        calendar: true,
      }),
    ).toBe('list')
  })
})

describe('calendar windows', () => {
  const anchor = new Date(2026, 10, 11)

  it('builds a Monday-Sunday month grid around November 2026', () => {
    const days = monthGrid(anchor)
    expect(days).toHaveLength(42)
    expect(civilKey(days[0])).toBe('2026-10-26')
    expect(civilKey(days[41])).toBe('2026-12-06')
    expect(days[0].getDay()).toBe(1)
    expect(days[41].getDay()).toBe(0)
  })

  it('uses the Monday of the visible week', () => {
    expect(civilKey(startOfWeek(anchor))).toBe('2026-11-09')
    const days = weekDays(anchor)
    expect(days.map((day) => civilKey(day))).toEqual([
      '2026-11-09',
      '2026-11-10',
      '2026-11-11',
      '2026-11-12',
      '2026-11-13',
      '2026-11-14',
      '2026-11-15',
    ])
  })

  it('keeps a day window to one local day and a week window to seven', () => {
    const day = windowForMode('day', anchor)
    expect(day.end.getTime() - day.start.getTime()).toBe(24 * 60 * 60 * 1000)
    expect(civilKey(day.start)).toBe('2026-11-11')

    const week = windowForMode('week', anchor)
    expect(civilKey(week.start)).toBe('2026-11-09')
    expect(civilKey(week.end)).toBe('2026-11-16')

    const month = windowForMode('month', anchor)
    const bounds = windowBoundsIso(month)
    expect(bounds.end < bounds.start).toBe(false)
    expect(bounds.start.endsWith('Z')).toBe(true)
    expect(bounds.end.endsWith('Z')).toBe(true)
  })
})

describe('calendar occurrence grouping', () => {
  const config = {
    dateStart: 'date_start',
    dateStop: 'date_stop',
    titleField: 'name',
    allDayField: 'all_day',
  }

  function span(record: ModelRecord) {
    const built = spanFromRecord(record, config, '#1d4ed8')
    expect(built).not.toBeNull()
    return built!
  }

  it('places an all-day event on its UTC dates and keeps the exclusive end off the grid', () => {
    const leave = span({
      id: 4,
      name: 'Leave',
      all_day: true,
      date_start: '2026-11-12T00:00:00Z',
      date_stop: '2026-11-13T00:00:00Z',
    })
    const timed = span({
      id: 2,
      name: 'Invoice',
      date_start: '2026-11-09T23:00:00Z',
      date_stop: '2026-11-10T01:00:00Z',
    })
    const days = weekDays(new Date(2026, 10, 11))
    const grouped = groupSpansByDay([leave, timed], days)

    expect(spansOnDay([leave], new Date(2026, 10, 12), true).map((item) => item.title)).toEqual(['Leave'])
    expect(spansOnDay([leave], new Date(2026, 10, 13), true)).toEqual([])
    expect(grouped.get('2026-11-12')?.some((item) => item.title === 'Leave')).toBe(true)
    expect(grouped.get('2026-11-13')?.some((item) => item.title === 'Leave')).toBe(false)
  })

  it('keeps calculated series slots off the drag path and keys them by master id plus start', () => {
    const series = span({
      id: 7,
      name: 'Stand-up',
      computed: true,
      rrule: 'FREQ=WEEKLY;BYDAY=MO,WE',
      occurrence_start: '2026-11-09T08:00:00Z',
      date_start: '2026-11-09T08:00:00Z',
      date_stop: '2026-11-09T08:30:00Z',
    })
    const simple = span({
      id: 8,
      name: 'Team point',
      date_start: '2026-11-09T10:00:00Z',
      date_stop: '2026-11-09T11:00:00Z',
    })
    expect(series.draggable).toBe(false)
    expect(series.series).toBe(true)
    expect(series.key).toBe('7@2026-11-09T08:00:00Z')
    expect(simple.draggable).toBe(true)

    const moved = calendarMovePatch(
      simple,
      new Date(simple.start.getTime() + 60 * 60 * 1000),
      { dateStart: 'date_start', dateStop: 'date_stop' },
      'datetime',
    )
    expect(moved.date_start).toBe(new Date(simple.start.getTime() + 60 * 60 * 1000).toISOString().replace('.000Z', 'Z'))
    expect(new Date(moved.date_stop).getTime() - new Date(moved.date_start).getTime()).toBe(60 * 60 * 1000)
  })

  it('packs overlapping timed events into side-by-side lanes', () => {
    const lanes = layoutTimedLanes([
      { key: 'a', start: 60, end: 120 },
      { key: 'b', start: 90, end: 150 },
      { key: 'c', start: 150, end: 180 },
    ])
    const byKey = new Map(lanes.map((item) => [item.key, item]))
    expect(byKey.get('a')).toMatchObject({ lane: 0, lanes: 2 })
    expect(byKey.get('b')).toMatchObject({ lane: 1, lanes: 2 })
    expect(byKey.get('c')).toMatchObject({ lane: 0, lanes: 1 })
  })

  it('builds an overlap domain and keeps calendar.event on the occurrences route', () => {
    expect(overlapDomain('date_start', 'date_stop', { start: '2026-11-09T00:00:00Z', end: '2026-11-15T23:59:59Z' })).toEqual([
      '&',
      ['date_start', '<=', '2026-11-15T23:59:59Z'],
      '|',
      ['date_stop', '>=', '2026-11-09T00:00:00Z'],
      ['date_stop', '=', null],
    ])
    expect(
      combineDomains([['name', 'ilike', 'stand']], overlapDomain('date_start', undefined, {
        start: '2026-11-09T00:00:00Z',
        end: '2026-11-09T23:59:59Z',
      })),
    ).toEqual([
      '&',
      ['name', 'ilike', 'stand'],
      '&',
      ['date_start', '>=', '2026-11-09T00:00:00Z'],
      ['date_start', '<=', '2026-11-09T23:59:59Z'],
    ])
    expect(occurrencesApiRoute({ model: 'calendar.event', api_prefix: 'calendar/events' })).toBe(
      '/api/calendar/events/occurrences/',
    )
    expect(occurrencesApiRoute({ model: 'project.task', api_prefix: 'project/tasks' })).toBeNull()
  })
})
