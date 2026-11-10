import { useEffect, useMemo, useRef, useState } from 'react'
import type { CSSProperties, RefObject } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { dedupedFetchJson } from '../api'
import {
  addDays,
  calendarDragPayload,
  civilKey,
  calendarMovePatch,
  colorForValue,
  formatFieldInstant,
  formatWindowTitle,
  groupSpansByDay,
  isHexColor,
  layoutTimedLanes,
  monthDropStart,
  monthGrid,
  parseCalendarDragPayload,
  sameCivilDay,
  shiftAnchor,
  spansFromRecords,
  spansOnDay,
  startOfDay,
  timedDropStart,
  weekdayLabels,
  weekDays,
  type CalendarMode,
  type CalendarSpan,
} from '../calendarUtils'
import { useModelFields } from '../fields'
import { recordDisplayName } from '../fields/parseValues'
import { createPathForListPage } from '../formValues'
import { apiPrefixFromModel } from '../pageMeta'
import { useModule } from '../ModuleContext'
import { useModel } from '../ModelContext'
import {
  detailUrlForRecord,
  useCreatePathForModel,
  useDetailPathForModel,
  useListPageForModel,
} from '../PagePathsContext'
import { ActionBar } from './ActionBar'
import { ViewPageLayout } from './ViewPageLayout'
import type { CalendarViewTemplateProps } from './types'
import type { ModelRecord } from '../types'

const MONTH_VISIBLE = 3
const HOURS = Array.from({ length: 24 }, (_, hour) => hour)

function detailPathForCalendarPage(pagePath: string): string {
  if (pagePath.includes(':')) {
    return pagePath.replace(/\/:[^/]+$/, '/:id')
  }
  return `${pagePath}/:id`
}

function eventStyle(color: string): CSSProperties {
  return { '--calendar-event-color': color } as CSSProperties
}

function minutesOnDay(span: CalendarSpan, day: Date): { start: number; end: number } {
  const dayStart = startOfDay(day).getTime()
  const dayEnd = addDays(startOfDay(day), 1).getTime()
  const start = Math.max(span.start.getTime(), dayStart)
  const end = Math.min(span.end.getTime(), dayEnd)
  return {
    start: (start - dayStart) / 60000,
    end: Math.max((end - dayStart) / 60000, (start - dayStart) / 60000 + 20),
  }
}

export function CalendarViewTemplate({
  page,
  rows,
  mode,
  anchor,
  loading = false,
  refreshing = false,
  error = null,
  onRefresh,
  onModeChange,
  onAnchorChange,
  onMoveRecord,
  movingKey = null,
  children,
  actionBar,
  filters,
}: CalendarViewTemplateProps) {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { name: moduleName } = useModule()
  const { name: modelName } = useModel()
  const calendar = page.calendar
  const { fieldsByName, loading: fieldsLoading, error: fieldsError } = useModelFields(page.model)
  const createPathFromRegistry = useCreatePathForModel(page.model)
  const detailPathFromRegistry = useDetailPathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)
  const createEnabled = page.create !== false
  const dragEnabled = page.write !== false
  const detailPath = detailPathFromRegistry ?? detailPathForCalendarPage(page.path)
  const scrollRef = useRef<HTMLDivElement>(null)
  const [dropTarget, setDropTarget] = useState<string | null>(null)
  const [colorRecords, setColorRecords] = useState<ModelRecord[]>([])

  const dateStart = calendar?.dateStart ?? ''
  const dateStop = calendar?.dateStop
  const colorField = calendar?.colorField
  const colorMeta = colorField ? fieldsByName.get(colorField) : undefined
  const relatedModel = colorMeta?.type === 'many2one' ? colorMeta.related_model : null
  const relatedList = useListPageForModel(relatedModel)
  const dateFieldType = dateStart ? fieldsByName.get(dateStart)?.type : undefined

  useEffect(() => {
    if (!relatedModel) {
      setColorRecords([])
      return
    }
    let cancelled = false
    const route =
      relatedList?.api_route ??
      `/api/${apiPrefixFromModel(relatedModel)}/`
    void dedupedFetchJson<ModelRecord[]>(route)
      .then((records) => {
        if (!cancelled) {
          setColorRecords(records)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setColorRecords([])
        }
      })
    return () => {
      cancelled = true
    }
  }, [relatedList?.api_route, relatedModel])

  const colorsById = useMemo(() => {
    const map = new Map<string, string>()
    for (const record of colorRecords) {
      if (record.id == null) {
        continue
      }
      const color = record.color
      if (typeof color === 'string' && isHexColor(color.trim())) {
        map.set(String(record.id), color.trim())
      }
    }
    return map
  }, [colorRecords])

  const selectionIndex = useMemo(() => {
    const map = new Map<string, number>()
    colorMeta?.selection?.forEach((option, index) => {
      map.set(option.value, index)
    })
    return map
  }, [colorMeta])

  const spans = useMemo(() => {
    if (!calendar) {
      return []
    }
    return spansFromRecords(rows, calendar, (record) =>
      colorForValue(
        colorField ? record[colorField] : null,
        colorsById,
        selectionIndex,
      ),
    )
  }, [calendar, colorField, colorsById, rows, selectionIndex])

  const days = mode === 'month' ? monthGrid(anchor) : mode === 'week' ? weekDays(anchor) : [startOfDay(anchor)]
  const grouped = useMemo(() => groupSpansByDay(spans, days), [days, spans])
  const labels = weekdayLabels(i18n.language)
  const title = formatWindowTitle(mode, anchor, i18n.language)

  useEffect(() => {
    const node = scrollRef.current
    if (!node || mode === 'month') {
      return
    }
    node.scrollTop = node.scrollHeight * (7 / 24)
  }, [mode, anchor])

  const showActionBar = onRefresh != null
  const resolvedActionBar =
    actionBar ??
    (showActionBar ? (
      <ActionBar
        actions={page.actions ?? []}
        placement="toolbar"
        createPath={createPath}
        createEnabled={createEnabled}
        onRefresh={onRefresh}
        refreshing={refreshing}
      />
    ) : null)

  const openRecord = (span: CalendarSpan) => {
    const detailUrl = detailUrlForRecord(detailPath, span.recordId)
    navigate(detailUrl)
  }

  const createAt = (slot: Date) => {
    if (!createEnabled || !createPath || !dateStart) {
      return
    }
    navigate(createPath, {
      state: {
        initialValues: {
          [dateStart]: formatFieldInstant(slot, dateFieldType),
        },
      },
    })
  }

  const moveSpan = (raw: string, nextStart: Date, allDayTarget: boolean) => {
    const payload = parseCalendarDragPayload(raw)
    if (!payload || payload.allDay !== allDayTarget) {
      return
    }
    const span = spans.find((item) => item.key === payload.key)
    if (!span?.draggable || !dragEnabled || !dateStart) {
      return
    }
    const patch = calendarMovePatch(
      span,
      nextStart,
      { dateStart, dateStop },
      dateFieldType,
    )
    void onMoveRecord(span.recordId, patch, span.key)
  }

  if (loading || fieldsLoading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  if (!calendar) {
    return <p className="page-status page-status--error">{t('calendar.missingConfig')}</p>
  }

  const loadError = error ?? fieldsError

  return (
    <ViewPageLayout
      moduleTitle={moduleName ?? ''}
      title={modelName ?? page.name ?? page.page_id}
      className="model-page--calendar"
      actionBar={resolvedActionBar}
      status={loadError ? <p className="page-status page-status--error">{loadError}</p> : undefined}
    >
      {filters}
      <div className="calendar">
        <div className="calendar-toolbar">
          <div className="calendar-toolbar__nav">
            <button type="button" onClick={() => onAnchorChange(shiftAnchor(mode, anchor, -1))}>
              {t('calendar.previous')}
            </button>
            <button type="button" onClick={() => onAnchorChange(startOfDay(new Date()))}>
              {t('calendar.today')}
            </button>
            <button type="button" onClick={() => onAnchorChange(shiftAnchor(mode, anchor, 1))}>
              {t('calendar.next')}
            </button>
          </div>
          <h2 className="calendar-toolbar__title">{title}</h2>
          <div className="calendar-modes" role="group" aria-label={t('calendar.mode')}>
            {(['month', 'week', 'day'] as CalendarMode[]).map((item) => (
              <button
                key={item}
                type="button"
                aria-pressed={mode === item}
                onClick={() => onModeChange(item)}
              >
                {t(`calendar.${item}`)}
              </button>
            ))}
          </div>
        </div>

        {colorRecords.length > 0 && (
          <ul className="calendar-legend">
            {colorRecords.map((record) => {
              const color = typeof record.color === 'string' ? record.color : ''
              if (!isHexColor(color)) {
                return null
              }
              return (
                <li key={String(record.id)}>
                  <span className="calendar-legend__swatch" style={{ background: color }} />
                  {recordDisplayName(record)}
                </li>
              )
            })}
          </ul>
        )}

        {mode === 'month' ? (
          <MonthGrid
            anchor={anchor}
            labels={labels}
            grouped={grouped}
            dropTarget={dropTarget}
            movingKey={movingKey}
            dragEnabled={dragEnabled}
            onCreate={createAt}
            onOpen={openRecord}
            onOpenDay={(day) => {
              onAnchorChange(startOfDay(day))
              onModeChange('day')
            }}
            onDragOver={setDropTarget}
            onDrop={(day, raw) => {
              setDropTarget(null)
              const payload = parseCalendarDragPayload(raw)
              if (!payload) {
                return
              }
              const span = spans.find((item) => item.key === payload.key)
              if (!span) {
                return
              }
              moveSpan(raw, monthDropStart(span, day), span.allDay)
            }}
          />
        ) : (
          <TimeGrid
            days={days}
            spans={spans}
            locale={i18n.language}
            scrollRef={scrollRef}
            dropTarget={dropTarget}
            movingKey={movingKey}
            dragEnabled={dragEnabled}
            createEnabled={createEnabled}
            onCreate={createAt}
            onOpen={openRecord}
            onDragOver={setDropTarget}
            onDropAllDay={(day, raw) => {
              setDropTarget(null)
              const payload = parseCalendarDragPayload(raw)
              const span = payload ? spans.find((item) => item.key === payload.key) : undefined
              if (!span) {
                return
              }
              moveSpan(raw, monthDropStart(span, day), span.allDay)
            }}
            onDropHour={(day, hour, raw) => {
              setDropTarget(null)
              moveSpan(raw, timedDropStart(day, hour), false)
            }}
          />
        )}
        {children}
      </div>
    </ViewPageLayout>
  )
}

function EventChip({
  span,
  showTime,
  dragEnabled,
  moving,
  onOpen,
}: {
  span: CalendarSpan
  showTime: boolean
  dragEnabled: boolean
  moving: boolean
  onOpen: () => void
}) {
  const { t, i18n } = useTranslation()
  const time = showTime
    ? new Intl.DateTimeFormat(i18n.language, { hour: '2-digit', minute: '2-digit' }).format(span.start)
    : ''
  const draggable = dragEnabled && span.draggable
  return (
    <button
      type="button"
      className={[
        'calendar-event',
        span.series ? 'calendar-event--series' : '',
        draggable ? 'calendar-event--draggable' : '',
        moving ? 'calendar-event--moving' : '',
      ]
        .filter(Boolean)
        .join(' ')}
      style={eventStyle(span.color)}
      draggable={draggable}
      title={span.series ? `${span.title} (${t('calendar.series')})` : span.title}
      onClick={(event) => {
        event.stopPropagation()
        onOpen()
      }}
      onDragStart={(event) => {
        event.stopPropagation()
        event.dataTransfer.effectAllowed = 'move'
        event.dataTransfer.setData('text/plain', calendarDragPayload(span))
      }}
    >
      {time && <span className="calendar-event__time">{time}</span>}
      <span className="calendar-event__title">{span.title}</span>
      {span.series && <span className="calendar-event__series">{t('calendar.series')}</span>}
    </button>
  )
}

function MonthGrid({
  anchor,
  labels,
  grouped,
  dropTarget,
  movingKey,
  dragEnabled,
  onCreate,
  onOpen,
  onOpenDay,
  onDragOver,
  onDrop,
}: {
  anchor: Date
  labels: string[]
  grouped: Map<string, CalendarSpan[]>
  dropTarget: string | null
  movingKey: string | null
  dragEnabled: boolean
  onCreate: (day: Date) => void
  onOpen: (span: CalendarSpan) => void
  onOpenDay: (day: Date) => void
  onDragOver: (target: string | null) => void
  onDrop: (day: Date, raw: string) => void
}) {
  const { t } = useTranslation()
  const today = startOfDay(new Date())
  return (
    <div className="calendar-month" role="grid">
      {labels.map((label) => (
        <div key={label} className="calendar-month__weekday" role="columnheader">
          {label}
        </div>
      ))}
      {monthGrid(anchor).map((day) => {
        const key = civilKey(day)
        const events = grouped.get(key) ?? []
        const visible = events.slice(0, MONTH_VISIBLE)
        const hidden = events.length - visible.length
        const inMonth = day.getMonth() === anchor.getMonth()
        return (
          <div
            key={key}
            role="gridcell"
            className={[
              'calendar-month__cell',
              inMonth ? '' : 'calendar-month__cell--outside',
              sameCivilDay(day, today) ? 'calendar-month__cell--today' : '',
              dropTarget === key ? 'calendar-month__cell--drop' : '',
            ]
              .filter(Boolean)
              .join(' ')}
            onDragOver={(event) => {
              event.preventDefault()
              event.dataTransfer.dropEffect = 'move'
              onDragOver(key)
            }}
            onDragLeave={() => onDragOver(null)}
            onDrop={(event) => {
              event.preventDefault()
              onDrop(day, event.dataTransfer.getData('text/plain'))
            }}
          >
            <button type="button" className="calendar-month__date" onClick={() => onCreate(startOfDay(day))}>
              {day.getDate()}
            </button>
            {visible.map((span) => (
              <EventChip
                key={span.key}
                span={span}
                showTime={!span.allDay}
                dragEnabled={dragEnabled}
                moving={movingKey === span.key}
                onOpen={() => onOpen(span)}
              />
            ))}
            {hidden > 0 && (
              <button type="button" className="calendar-month__more" onClick={() => onOpenDay(day)}>
                {t('calendar.more', { count: hidden })}
              </button>
            )}
          </div>
        )
      })}
    </div>
  )
}

function TimeGrid({
  days,
  spans,
  locale,
  scrollRef,
  dropTarget,
  movingKey,
  dragEnabled,
  createEnabled,
  onCreate,
  onOpen,
  onDragOver,
  onDropAllDay,
  onDropHour,
}: {
  days: Date[]
  spans: CalendarSpan[]
  locale: string
  scrollRef: RefObject<HTMLDivElement | null>
  dropTarget: string | null
  movingKey: string | null
  dragEnabled: boolean
  createEnabled: boolean
  onCreate: (slot: Date) => void
  onOpen: (span: CalendarSpan) => void
  onDragOver: (target: string | null) => void
  onDropAllDay: (day: Date, raw: string) => void
  onDropHour: (day: Date, hour: number, raw: string) => void
}) {
  const { t } = useTranslation()
  const today = new Date()
  const heading = new Intl.DateTimeFormat(locale, { weekday: 'short', day: 'numeric' })
  const hourLabel = new Intl.DateTimeFormat(locale, { hour: 'numeric' })
  const single = days.length === 1

  return (
    <div
      ref={scrollRef}
      className={single ? 'calendar-time calendar-time--day' : 'calendar-time'}
      style={{ '--calendar-days': days.length } as CSSProperties}
    >
      <div className="calendar-time__head">
        <div />
        {days.map((day) => (
          <div
            key={day.toISOString()}
            className={
              sameCivilDay(day, today)
                ? 'calendar-time__heading calendar-time__heading--today'
                : 'calendar-time__heading'
            }
          >
            {heading.format(day)}
          </div>
        ))}
      </div>
      <div className="calendar-time__allday">
        <div className="calendar-time__allday-label">{t('calendar.allDay')}</div>
        {days.map((day) => {
          const key = `all:${day.toDateString()}`
          return (
            <div
              key={key}
              className={[
                'calendar-time__allday-cell',
                dropTarget === key ? 'calendar-time__allday-cell--drop' : '',
              ]
                .filter(Boolean)
                .join(' ')}
              onDragOver={(event) => {
                event.preventDefault()
                onDragOver(key)
              }}
              onDragLeave={() => onDragOver(null)}
              onDrop={(event) => {
                event.preventDefault()
                onDropAllDay(day, event.dataTransfer.getData('text/plain'))
              }}
            >
              {spansOnDay(spans, day, true).map((span) => (
                <EventChip
                  key={span.key}
                  span={span}
                  showTime={false}
                  dragEnabled={dragEnabled}
                  moving={movingKey === span.key}
                  onOpen={() => onOpen(span)}
                />
              ))}
            </div>
          )
        })}
      </div>
      <div className="calendar-time__body">
          <div className="calendar-time__hours">
            {HOURS.map((hour) => (
              <div key={hour} className="calendar-time__hour">
                {hourLabel.format(new Date(2026, 0, 1, hour))}
              </div>
            ))}
          </div>
          {days.map((day) => (
            <DayColumn
              key={day.toISOString()}
              day={day}
              events={spansOnDay(spans, day, false)}
              dropTarget={dropTarget}
              movingKey={movingKey}
              dragEnabled={dragEnabled}
              createEnabled={createEnabled}
              today={today}
              onCreate={onCreate}
              onOpen={onOpen}
              onDragOver={onDragOver}
              onDropHour={onDropHour}
            />
          ))}
      </div>
    </div>
  )
}

function DayColumn({
  day,
  events,
  dropTarget,
  movingKey,
  dragEnabled,
  createEnabled,
  today,
  onCreate,
  onOpen,
  onDragOver,
  onDropHour,
}: {
  day: Date
  events: CalendarSpan[]
  dropTarget: string | null
  movingKey: string | null
  dragEnabled: boolean
  createEnabled: boolean
  today: Date
  onCreate: (slot: Date) => void
  onOpen: (span: CalendarSpan) => void
  onDragOver: (target: string | null) => void
  onDropHour: (day: Date, hour: number, raw: string) => void
}) {
  const timed = events
  const placed = layoutTimedLanes(
    timed.map((span) => {
      const range = minutesOnDay(span, day)
      return { key: span.key, start: range.start, end: range.end }
    }),
  )
  const lanes = new Map(placed.map((item) => [item.key, item]))
  const nowMinutes = sameCivilDay(day, today)
    ? (today.getTime() - startOfDay(today).getTime()) / 60000
    : null

  return (
    <div className={dropTarget === `day:${day.toDateString()}` ? 'calendar-time__column calendar-time__column--drop' : 'calendar-time__column'}>
      {HOURS.map((hour) => {
        const key = `${day.toDateString()}:${hour}`
        return (
          <div
            key={hour}
            className={
              dropTarget === key ? 'calendar-time__slot calendar-time__slot--drop' : 'calendar-time__slot'
            }
            onDragOver={(event) => {
              event.preventDefault()
              onDragOver(key)
            }}
            onDragLeave={() => onDragOver(null)}
            onDrop={(event) => {
              event.preventDefault()
              onDropHour(day, hour, event.dataTransfer.getData('text/plain'))
            }}
          >
            {createEnabled && (
              <button
                type="button"
                aria-label={hour.toString()}
                onClick={() => onCreate(timedDropStart(day, hour))}
              />
            )}
          </div>
        )
      })}
      <div className="calendar-time__events">
        {timed.map((span) => {
          const range = minutesOnDay(span, day)
          const lane = lanes.get(span.key)
          const width = 100 / (lane?.lanes ?? 1)
          const left = (lane?.lane ?? 0) * width
          return (
            <div
              key={span.key}
              style={{
                position: 'absolute',
                top: `${(range.start / 1440) * 100}%`,
                height: `${(Math.max(range.end - range.start, 20) / 1440) * 100}%`,
                left: `calc(${left}% + 2px)`,
                width: `calc(${width}% - 4px)`,
              }}
            >
              <EventChip
                span={span}
                showTime
                dragEnabled={dragEnabled}
                moving={movingKey === span.key}
                onOpen={() => onOpen(span)}
              />
            </div>
          )
        })}
      </div>
      {nowMinutes != null && (
        <div className="calendar-time__now" style={{ top: `${(nowMinutes / 1440) * 100}%` }} />
      )}
    </div>
  )
}
