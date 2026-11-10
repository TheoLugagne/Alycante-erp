import { parseRelationalRef, recordDisplayName } from './fields/parseValues'
import type { PageDefinition, ModelRecord } from './types'

export type CalendarMode = 'month' | 'week' | 'day'

/** Monday. The month and week grids share this start so a week is always seven columns. */
export const WEEK_START = 1

export const CALENDAR_FALLBACK_COLORS = [
  '#1d4ed8',
  '#166534',
  '#a16207',
  '#7c3aed',
  '#be123c',
  '#0f766e',
]

const POINT_DISPLAY_MS = 30 * 60 * 1000

export interface CalendarWindow {
  /** Inclusive local start. */
  start: Date
  /** Exclusive local end. */
  end: Date
}

export interface CalendarSpan {
  key: string
  recordId: number | string
  title: string
  /** Timed spans are absolute instants. All-day spans use UTC midnights. */
  start: Date
  end: Date
  allDay: boolean
  hasStop: boolean
  computed: boolean
  series: boolean
  draggable: boolean
  color: string
  record: ModelRecord
}

export interface CalendarDragPayload {
  key: string
  recordId: number | string
  allDay: boolean
}

export interface LaneLayout {
  key: string
  lane: number
  lanes: number
}

export function startOfDay(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate())
}

export function addDays(date: Date, days: number): Date {
  const next = new Date(date.getTime())
  next.setDate(next.getDate() + days)
  return next
}

export function startOfWeek(date: Date): Date {
  const start = startOfDay(date)
  const delta = (start.getDay() - WEEK_START + 7) % 7
  return addDays(start, -delta)
}

export function startOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1)
}

export function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

export function civilKey(date: Date, utc = false): string {
  const year = utc ? date.getUTCFullYear() : date.getFullYear()
  const month = utc ? date.getUTCMonth() : date.getMonth()
  const day = utc ? date.getUTCDate() : date.getDate()
  return `${year}-${pad2(month + 1)}-${pad2(day)}`
}

export function anchorParam(date: Date): string {
  return civilKey(startOfDay(date))
}

export function parseAnchor(value: string | null, fallback = new Date()): Date {
  if (value == null || !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return startOfDay(fallback)
  }
  const [year, month, day] = value.split('-').map(Number)
  const date = new Date(year, month - 1, day)
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) {
    return startOfDay(fallback)
  }
  return date
}

export function calendarModeFromSearch(params: URLSearchParams): CalendarMode {
  const mode = params.get('mode')
  if (mode === 'week' || mode === 'day' || mode === 'month') {
    return mode
  }
  return 'month'
}

/** Six weeks, Monday through Sunday, covering the anchor's month. */
export function monthGrid(anchor: Date): Date[] {
  const first = startOfWeek(startOfMonth(anchor))
  return Array.from({ length: 42 }, (_, index) => addDays(first, index))
}

export function weekDays(anchor: Date): Date[] {
  const first = startOfWeek(anchor)
  return Array.from({ length: 7 }, (_, index) => addDays(first, index))
}

export function windowForMode(mode: CalendarMode, anchor: Date): CalendarWindow {
  if (mode === 'day') {
    const start = startOfDay(anchor)
    return { start, end: addDays(start, 1) }
  }
  if (mode === 'week') {
    const start = startOfWeek(anchor)
    return { start, end: addDays(start, 7) }
  }
  const days = monthGrid(anchor)
  return { start: days[0], end: addDays(days[41], 1) }
}

export function shiftAnchor(mode: CalendarMode, anchor: Date, delta: number): Date {
  if (mode === 'month') {
    return new Date(anchor.getFullYear(), anchor.getMonth() + delta, 1)
  }
  if (mode === 'week') {
    return addDays(startOfDay(anchor), delta * 7)
  }
  return addDays(startOfDay(anchor), delta)
}

export function formatUtcIso(date: Date): string {
  return date.toISOString().replace(/\.\d{3}Z$/, 'Z')
}

/** Inclusive end sent to the API, one second before the exclusive window end. */
export function windowBoundsIso(window: CalendarWindow): { start: string; end: string } {
  return {
    start: formatUtcIso(window.start),
    end: formatUtcIso(new Date(window.end.getTime() - 1000)),
  }
}

export function formatWindowTitle(mode: CalendarMode, anchor: Date, locale: string): string {
  if (mode === 'month') {
    return new Intl.DateTimeFormat(locale, { month: 'long', year: 'numeric' }).format(anchor)
  }
  if (mode === 'day') {
    return new Intl.DateTimeFormat(locale, {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    }).format(anchor)
  }
  const start = startOfWeek(anchor)
  const end = addDays(start, 6)
  const day = new Intl.DateTimeFormat(locale, { day: 'numeric' })
  const month = new Intl.DateTimeFormat(locale, { month: 'short' })
  const year = new Intl.DateTimeFormat(locale, { year: 'numeric' })
  if (start.getMonth() === end.getMonth() && start.getFullYear() === end.getFullYear()) {
    return `${day.format(start)}–${day.format(end)} ${month.format(start)} ${year.format(start)}`
  }
  return `${day.format(start)} ${month.format(start)} – ${day.format(end)} ${month.format(end)} ${year.format(end)}`
}

export function weekdayLabels(locale: string): string[] {
  const monday = new Date(2026, 10, 9)
  return Array.from({ length: 7 }, (_, index) =>
    new Intl.DateTimeFormat(locale, { weekday: 'short' }).format(addDays(monday, index)),
  )
}

export function occurrencesApiRoute(page: Pick<PageDefinition, 'model' | 'api_prefix'>): string | null {
  if (page.model !== 'calendar.event' || !page.api_prefix) {
    return null
  }
  return `/api/${page.api_prefix}/occurrences/`
}

export function occurrencesRequestUrl(
  route: string,
  bounds: { start: string; end: string },
): string {
  const params = new URLSearchParams({ start: bounds.start, end: bounds.end })
  return `${route}?${params.toString()}`
}

export function overlapDomain(
  dateStart: string,
  dateStop: string | undefined,
  bounds: { start: string; end: string },
): unknown[] {
  if (!dateStop) {
    return [
      '&',
      [dateStart, '>=', bounds.start],
      [dateStart, '<=', bounds.end],
    ]
  }
  return [
    '&',
    [dateStart, '<=', bounds.end],
    '|',
    [dateStop, '>=', bounds.start],
    [dateStop, '=', null],
  ]
}

function toPrefix(domain: unknown[]): unknown[] {
  if (domain.some((term) => term === '&' || term === '|' || term === '!')) {
    return domain
  }
  let expr: unknown[] = [domain[0]]
  for (let index = 1; index < domain.length; index += 1) {
    expr = ['&', ...expr, domain[index]]
  }
  return expr
}

export function combineDomains(userDomain: unknown[], windowDomain: unknown[]): unknown[] {
  if (userDomain.length === 0) {
    return windowDomain
  }
  if (windowDomain.length === 0) {
    return userDomain
  }
  return ['&', ...toPrefix(userDomain), ...toPrefix(windowDomain)]
}

export function parseInstant(value: unknown): Date | null {
  if (value == null || value === '' || value === false) {
    return null
  }
  if (value instanceof Date) {
    return Number.isNaN(value.getTime()) ? null : value
  }
  const text = String(value).trim()
  if (/^\d{4}-\d{2}-\d{2}$/.test(text)) {
    const [year, month, day] = text.split('-').map(Number)
    return new Date(Date.UTC(year, month - 1, day))
  }
  const parsed = Date.parse(text)
  if (Number.isNaN(parsed)) {
    return null
  }
  return new Date(parsed)
}

export function isHexColor(value: string): boolean {
  return /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.test(value)
}

function hashKey(value: string): number {
  let hash = 0
  for (let index = 0; index < value.length; index += 1) {
    hash = (hash * 31 + value.charCodeAt(index)) % CALENDAR_FALLBACK_COLORS.length
  }
  return hash
}

export function colorForValue(
  value: unknown,
  colorsById: Map<string, string>,
  selectionIndex?: Map<string, number>,
): string {
  const ref = parseRelationalRef(value)
  if (ref) {
    return colorsById.get(String(ref.id)) ?? CALENDAR_FALLBACK_COLORS[Math.abs(ref.id) % CALENDAR_FALLBACK_COLORS.length]
  }
  if (typeof value === 'string' && isHexColor(value.trim())) {
    return value.trim()
  }
  if (value == null || value === '' || value === false) {
    return CALENDAR_FALLBACK_COLORS[0]
  }
  const key = String(value)
  const index = selectionIndex?.get(key)
  if (index != null) {
    return CALENDAR_FALLBACK_COLORS[index % CALENDAR_FALLBACK_COLORS.length]
  }
  return CALENDAR_FALLBACK_COLORS[hashKey(key)]
}

function utcDay(date: Date): Date {
  return new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()))
}

function addUtcDays(date: Date, days: number): Date {
  const next = new Date(date.getTime())
  next.setUTCDate(next.getUTCDate() + days)
  return next
}

function seriesRecord(record: ModelRecord): boolean {
  if (record.computed === true) {
    return true
  }
  return typeof record.rrule === 'string' && record.rrule.trim() !== ''
}

function spanTitle(record: ModelRecord, titleField: string): string {
  const value = record[titleField]
  if (value != null && typeof value === 'object') {
    return recordDisplayName(value as Record<string, unknown>)
  }
  if (typeof value === 'string' && value.trim()) {
    return value
  }
  if (typeof record.name === 'string' && record.name.trim()) {
    return record.name
  }
  return record.id != null ? `#${record.id}` : ''
}

export function spanFromRecord(
  record: ModelRecord,
  config: { dateStart: string; dateStop?: string; titleField: string; allDayField?: string },
  color: string,
): CalendarSpan | null {
  if (record.id == null) {
    return null
  }
  const startInstant = parseInstant(record[config.dateStart])
  if (!startInstant) {
    return null
  }
  const stopInstant = config.dateStop ? parseInstant(record[config.dateStop]) : null
  const hasStop = stopInstant != null && stopInstant.getTime() > startInstant.getTime()
  const allDay = config.allDayField ? record[config.allDayField] === true : false
  const series = seriesRecord(record)
  const origin = record.occurrence_start ?? record[config.dateStart]
  const originKey = typeof origin === 'string' ? origin : formatUtcIso(startInstant)
  const start = allDay ? utcDay(startInstant) : startInstant
  const end = allDay
    ? hasStop && stopInstant
      ? utcDay(stopInstant)
      : addUtcDays(start, 1)
    : hasStop && stopInstant
      ? stopInstant
      : new Date(startInstant.getTime() + POINT_DISPLAY_MS)

  return {
    key: `${record.id}@${originKey}`,
    recordId: record.id,
    title: spanTitle(record, config.titleField),
    start,
    end,
    allDay,
    hasStop,
    computed: record.computed === true,
    series,
    draggable: record.computed !== true && !series,
    color,
    record,
  }
}

export function spansFromRecords(
  rows: ModelRecord[],
  config: { dateStart: string; dateStop?: string; titleField: string; allDayField?: string; colorField?: string },
  colorFor: (record: ModelRecord) => string,
): CalendarSpan[] {
  const spans: CalendarSpan[] = []
  for (const row of rows) {
    const span = spanFromRecord(row, config, config.colorField ? colorFor(row) : CALENDAR_FALLBACK_COLORS[0])
    if (span) {
      spans.push(span)
    }
  }
  spans.sort((left, right) => left.start.getTime() - right.start.getTime() || left.title.localeCompare(right.title))
  return spans
}

function allDayCovers(span: CalendarSpan, day: Date): boolean {
  const cell = civilKey(day)
  return cell >= civilKey(span.start, true) && cell < civilKey(span.end, true)
}

function timedCovers(span: CalendarSpan, day: Date): boolean {
  const start = startOfDay(day)
  const end = addDays(start, 1)
  return span.start < end && span.end > start
}

export function spansOnDay(spans: CalendarSpan[], day: Date, allDay: boolean): CalendarSpan[] {
  return spans.filter((span) => (allDay ? span.allDay && allDayCovers(span, day) : !span.allDay && timedCovers(span, day)))
}

export function groupSpansByDay(spans: CalendarSpan[], days: Date[]): Map<string, CalendarSpan[]> {
  const grouped = new Map<string, CalendarSpan[]>()
  for (const day of days) {
    const key = civilKey(day)
    grouped.set(key, spans.filter((span) => (span.allDay ? allDayCovers(span, day) : timedCovers(span, day))))
  }
  return grouped
}

export function layoutTimedLanes(items: { key: string; start: number; end: number }[]): LaneLayout[] {
  const sorted = [...items].sort((left, right) => left.start - right.start || left.end - right.end)
  const result: LaneLayout[] = []
  let cluster: { key: string; start: number; end: number }[] = []
  let clusterEnd = -Infinity

  const flush = () => {
    if (cluster.length === 0) {
      return
    }
    const laneEnds: number[] = []
    const placed: { key: string; lane: number }[] = []
    for (const item of cluster) {
      let lane = laneEnds.findIndex((end) => end <= item.start)
      if (lane === -1) {
        lane = laneEnds.length
        laneEnds.push(item.end)
      } else {
        laneEnds[lane] = item.end
      }
      placed.push({ key: item.key, lane })
    }
    const lanes = Math.max(laneEnds.length, 1)
    for (const item of placed) {
      result.push({ key: item.key, lane: item.lane, lanes })
    }
    cluster = []
    clusterEnd = -Infinity
  }

  for (const item of sorted) {
    if (cluster.length > 0 && item.start >= clusterEnd) {
      flush()
    }
    cluster.push(item)
    clusterEnd = Math.max(clusterEnd, item.end)
  }
  flush()
  return result
}

export function formatFieldInstant(
  date: Date,
  fieldType: string | undefined,
  allDay = false,
): string {
  if (fieldType === 'date') {
    return civilKey(date, allDay)
  }
  return formatUtcIso(date)
}

export function calendarMovePatch(
  span: CalendarSpan,
  nextStart: Date,
  fields: { dateStart: string; dateStop?: string },
  fieldType: string | undefined,
): Record<string, string> {
  const delta = nextStart.getTime() - span.start.getTime()
  const patch: Record<string, string> = {
    [fields.dateStart]: formatFieldInstant(nextStart, fieldType, span.allDay),
  }
  if (fields.dateStop && span.hasStop) {
    patch[fields.dateStop] = formatFieldInstant(
      new Date(span.end.getTime() + delta),
      fieldType,
      span.allDay,
    )
  }
  return patch
}

export function timedDropStart(day: Date, hour: number): Date {
  const next = startOfDay(day)
  next.setHours(hour, 0, 0, 0)
  return next
}

export function monthDropStart(span: CalendarSpan, day: Date): Date {
  if (span.allDay) {
    return new Date(Date.UTC(day.getFullYear(), day.getMonth(), day.getDate()))
  }
  const next = startOfDay(day)
  next.setHours(span.start.getHours(), span.start.getMinutes(), span.start.getSeconds(), 0)
  return next
}

export function calendarDragPayload(span: CalendarSpan): string {
  return JSON.stringify({
    key: span.key,
    recordId: span.recordId,
    allDay: span.allDay,
  } satisfies CalendarDragPayload)
}

export function parseCalendarDragPayload(raw: string): CalendarDragPayload | null {
  try {
    const parsed = JSON.parse(raw) as Partial<CalendarDragPayload>
    if (parsed == null || typeof parsed !== 'object') {
      return null
    }
    if (typeof parsed.key !== 'string' || (typeof parsed.recordId !== 'string' && typeof parsed.recordId !== 'number')) {
      return null
    }
    return { key: parsed.key, recordId: parsed.recordId, allDay: parsed.allDay === true }
  } catch {
    return null
  }
}

export function sameCivilDay(left: Date, right: Date): boolean {
  return civilKey(left) === civilKey(right)
}
