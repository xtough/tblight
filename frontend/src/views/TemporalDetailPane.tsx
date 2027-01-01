import { useBegehungenDay, useBegehungenMonth, useBegehungenYear, useOwner } from '../api/queries.ts'
import { useState } from 'react'
import { Button } from 'react-aria-components'
import { AscentEditor } from './AscentEditor.tsx'
import editStyles from '../components/EditControls.module.css'
import type {
  BegehungenDayItem,
  BegehungenMonthDayItem,
  BegehungenTreeMonthItem,
  TemporalFilterParams,
  TemporalSummary,
} from '../api/types.ts'
import { MslIndicator, RouteGrade } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { OrderedTable } from '../components/OrderedTable.tsx'
import { DetailPanel, DetailSection, KeyValue } from '../components/DetailPanel.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { YearHeatmap } from '../components/YearHeatmap.tsx'
import { formatCount, orDash } from '../domain/format.ts'
import {
  formatDayLabel,
  formatDayShort,
  formatMonthName,
  type TemporalSelection,
} from '../domain/temporal.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import viewStyles from './BegehungenView.module.css'
import { TagesnotizEditor } from './TagesnotizEditor.tsx'

function SummaryKeyValue({ summary, includeDays = true }: { summary: TemporalSummary; includeDays?: boolean }) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const items: [string, string][] = [
    [t('col.begehungen'), fmt(summary.N_TOTAL)],
    [t('begehungen.roleLead'), fmt(summary.N_LEAD)],
    [t('begehungen.roleFollow'), fmt(summary.N_FOLLOW)],
    [t('begehungen.roleAttempts'), fmt(summary.N_ATTEMPTS)],
  ]
  if (summary.N_OTHER > 0) {
    items.push([t('begehungen.roleOther'), fmt(summary.N_OTHER)])
  }
  if (includeDays) {
    items.push([t('col.tage'), fmt(summary.N_TAGE)])
  }
  items.push(
    [t('col.routen'), fmt(summary.N_WEGE)],
    [t('col.gipfelCount'), fmt(summary.N_GIPFEL)],
    [t('col.gebiete'), fmt(summary.N_GEBIETE)],
  )
  return (
    <DetailSection title={t('detail.overview')}>
      <KeyValue items={items} />
    </DetailSection>
  )
}

function YearPane({
  year,
  filters,
  onSelect,
  onClose,
}: {
  year: number
  filters: TemporalFilterParams
  onSelect: (sel: TemporalSelection) => void
  onClose: () => void
}) {
  const { t, locale } = useI18n()
  const query = useBegehungenYear(year, filters)
  const fmt = (n: number) => formatCount(n, locale)

  return (
    <DetailPanel isOpen mode="responsive" onClose={onClose} title={String(year)}>
      <QueryView query={query}>
        {(data) => (
          <>
            <SummaryKeyValue summary={data.summary} />

            <DetailSection title={t('begehungen.heatmapTitle', { year })}>
              <YearHeatmap
                year={year}
                days={data.days}
                onSelectDay={(y, m, d) => onSelect({ level: 'day', year: y, month: m, day: d })}
              />
            </DetailSection>

            {data.months.length > 0 ? (
              <DetailSection title={t('begehungen.months', { count: data.months.length })}>
                <DataTable<BegehungenTreeMonthItem>
                  label={t('begehungen.monthsTable')}
                  rows={data.months}
                  rowKey={(m) => `${m.YEAR}-${m.MONTH}`}
                  onRowClick={(m) => onSelect({ level: 'month', year: m.YEAR, month: m.MONTH })}
                  columns={[
                    {
                      header: t('col.monat'),
                      cell: (m) => (
                        <>
                          <strong>{formatMonthName(m.MONTH, locale)}</strong>
                          {m.N_NOTIZEN > 0 ? (
                            <>
                              {' '}
                              <span className={viewStyles.noteBadge}>{t('begehungen.dayNoteBadge')}</span>
                            </>
                          ) : null}
                        </>
                      ),
                    },
                    { header: t('col.tage'), cell: (m) => fmt(m.N_TAGE) },
                    { header: t('col.begehungenShort'), cell: (m) => fmt(m.N_TOTAL) },
                    { header: t('col.lead'), cell: (m) => fmt(m.N_LEAD) },
                    { header: t('col.follow'), cell: (m) => fmt(m.N_FOLLOW) },
                    { header: t('col.attempts'), cell: (m) => fmt(m.N_ATTEMPTS) },
                  ]}
                />
              </DetailSection>
            ) : (
              <Empty>{t('begehungen.empty')}</Empty>
            )}
          </>
        )}
      </QueryView>
    </DetailPanel>
  )
}

function MonthPane({
  year,
  month,
  filters,
  onSelect,
  onClose,
}: {
  year: number
  month: number
  filters: TemporalFilterParams
  onSelect: (sel: TemporalSelection) => void
  onClose: () => void
}) {
  const { t, locale } = useI18n()
  const query = useBegehungenMonth(year, month, filters)
  const fmt = (n: number) => formatCount(n, locale)
  const title = `${formatMonthName(month, locale)} ${year}`

  return (
    <DetailPanel isOpen mode="responsive" onClose={onClose} title={title}>
      <QueryView query={query}>
        {(data) => (
          <>
            <SummaryKeyValue summary={data.summary} />

            {data.days.length > 0 ? (
              <DetailSection title={t('begehungen.days', { count: data.days.length })}>
                <DataTable<BegehungenMonthDayItem>
                  label={t('begehungen.daysTable')}
                  rows={data.days}
                  rowKey={(d) => d.DATUM}
                  onRowClick={(d) => onSelect({ level: 'day', year: d.YEAR, month: d.MONTH, day: d.DAY })}
                  columns={[
                    {
                      header: t('col.datum'),
                      cell: (d) => (
                        <>
                          <strong>{formatDayShort(d.YEAR, d.MONTH, d.DAY, locale)}</strong>
                          {d.N_NOTIZEN > 0 ? (
                            <>
                              {' '}
                              <span className={viewStyles.noteBadge}>{t('begehungen.dayNoteBadge')}</span>
                            </>
                          ) : null}
                        </>
                      ),
                      className: 'nowrap',
                    },
                    { header: t('col.gebiet'), cell: (d) => orDash(d.GEBIETE), className: 'text-dim' },
                    { header: t('col.begehungenShort'), cell: (d) => fmt(d.N_TOTAL) },
                    { header: t('col.lead'), cell: (d) => fmt(d.N_LEAD) },
                    { header: t('col.follow'), cell: (d) => fmt(d.N_FOLLOW) },
                    { header: t('col.attempts'), cell: (d) => fmt(d.N_ATTEMPTS) },
                  ]}
                />
              </DetailSection>
            ) : (
              <Empty>{t('begehungen.empty')}</Empty>
            )}
          </>
        )}
      </QueryView>
    </DetailPanel>
  )
}

function DayPane({
  year,
  month,
  day,
  filters,
  hasOwner,
  onOpenBegehung,
  onClose,
}: {
  year: number
  month: number
  day: number
  filters: TemporalFilterParams
  hasOwner: boolean
  onOpenBegehung: (id: number) => void
  onClose: () => void
}) {
  const { t, locale } = useI18n()
  const query = useBegehungenDay(year, month, day, filters)
  const title = formatDayLabel(year, month, day, locale)
  const [creating, setCreating] = useState(false)
  const [editingNote, setEditingNote] = useState(false)
  const owner = useOwner()
  const date = `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}-${String(day).padStart(2, '0')}`

  return (
    <DetailPanel isOpen editing={creating || editingNote} mode="responsive" onClose={onClose} title={title} subtitle={date} actions={creating ? undefined : <Button type="button" className={editStyles.button} onPress={() => setCreating(true)}>{t('edit.addAscent')}</Button>}>
      {creating ? <AscentEditor date={date} ownerId={owner.data?.owner?.ID} onCancel={() => setCreating(false)} onSaved={(record) => { setCreating(false); onOpenBegehung(record.ID) }} /> : <QueryView query={query}>
        {(data) => (
          <>
            <SummaryKeyValue summary={data.summary} includeDays={false} />

            <TagesnotizEditor key={data.DATUM} datum={data.DATUM} notes={data.tagesnotizen} canEdit={hasOwner} onEditingChange={setEditingNote} />

            <DetailSection title={t('begehungen.dayAscents', { count: data.items.length })}>
              {data.items.length > 0 ? (
                <OrderedTable<BegehungenDayItem>
                  position={(b) => ({ entity: 'begehungen', id: b.ID, datum: date })}
                  textValue={(b) => orDash(b.WEG)}
                  label={t('begehungen.dayAscentsTable')}
                  rows={data.items}
                  rowKey={(b) => b.ID}
                  onRowClick={(b) => onOpenBegehung(b.ID)}
                  columns={[
                    { header: t('col.gebiet'), cell: (b) => orDash(b.GEBIET), className: 'text-dim' },
                    { header: t('col.gipfel'), cell: (b) => orDash(b.GIPFEL) },
                    {
                      header: t('col.weg'),
                      cell: (b) => (
                        <>
                          <strong>{orDash(b.WEG)}</strong> <MslIndicator source={b} />
                        </>
                      ),
                    },
                    { header: t('col.grad'), cell: (b) => <RouteGrade grdx={b.GRDX} text={b.GRAD_TEXT} grdo={b.GRDO} /> },
                    {
                      header: t('col.stil'),
                      cell: (b) =>
                        b.STIL || b.VERSUCH || !b.EIGENE ? (
                          <>
                            {b.STIL ? <span className="tag">{b.STIL}</span> : null}
                            {b.VERSUCH ? <span className="tag">{t('begehung.attempt')}</span> : null}
                            {!b.EIGENE ? <span className="tag">{t('weg.foreign')}</span> : null}
                          </>
                        ) : (
                          '–'
                        ),
                    },
                    { header: t('col.partner'), cell: (b) => orDash(b.PARTNER) },
                  ]}
                />
              ) : (
                <Empty>{t('begehungen.noAscentsOnDay')}</Empty>
              )}
            </DetailSection>
          </>
        )}
      </QueryView>}
    </DetailPanel>
  )
}

export function TemporalDetailPane({
  valid,
  selection,
  filters,
  hasOwner,
  onSelect,
  onOpenBegehung,
  onClose,
}: {
  valid: boolean
  selection: TemporalSelection | undefined
  filters: TemporalFilterParams
  hasOwner: boolean
  onSelect: (sel: TemporalSelection) => void
  onOpenBegehung: (id: number) => void
  onClose: () => void
}) {
  const { t } = useI18n()

  if (!valid) {
    return (
      <DetailPanel isOpen mode="responsive" onClose={onClose} title={t('begehungen.invalidDate')}>
        <Empty>{t('begehungen.invalidDate')}</Empty>
      </DetailPanel>
    )
  }

  if (!selection) return null

  if (selection.level === 'year') {
    return <YearPane year={selection.year} filters={filters} onSelect={onSelect} onClose={onClose} />
  }
  if (selection.level === 'month') {
    return (
      <MonthPane
        year={selection.year}
        month={selection.month}
        filters={filters}
        onSelect={onSelect}
        onClose={onClose}
      />
    )
  }
  return (
    <DayPane
      year={selection.year}
      month={selection.month}
      day={selection.day}
      filters={filters}
      hasOwner={hasOwner}
      onOpenBegehung={onOpenBegehung}
      onClose={onClose}
    />
  )
}
