import type { YearHeatmapDay } from '../api/types.ts'
import { formatCount } from '../domain/format.ts'
import { buildYearHeatmap, type HeatmapLevel } from '../domain/heatmap.ts'
import { formatDayLabel, formatMonthShort, formatRoleBreakdown, formatWeekdayShort } from '../domain/temporal.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './YearHeatmap.module.css'

const LEVEL_CLASS: Record<HeatmapLevel, string> = {
  0: styles.level0 ?? '',
  1: styles.level1 ?? '',
  2: styles.level2 ?? '',
  3: styles.level3 ?? '',
  4: styles.level4 ?? '',
}

interface YearHeatmapProps {
  year: number
  days: YearHeatmapDay[]
  onSelectDay: (year: number, month: number, day: number) => void
}

export function YearHeatmap({ year, days, onSelectDay }: YearHeatmapProps) {
  const { t, locale } = useI18n()
  const grid = buildYearHeatmap(year, days)
  const colTemplate = { gridTemplateColumns: `repeat(${grid.weeks.length}, 11px)` }

  const monthAtWeek = new Map<number, number>()
  for (const m of grid.monthLabels) {
    if (!monthAtWeek.has(m.weekIndex)) monthAtWeek.set(m.weekIndex, m.month)
  }

  const roleLabels = {
    lead: t('begehungen.leadShort'),
    follow: t('begehungen.followShort'),
    attempt: t('begehungen.attemptShort'),
    other: t('begehungen.otherShort'),
  }

  const cellLabel = (cellYear: number, month: number, day: number, entry: YearHeatmapDay | undefined): string => {
    const dateText = formatDayLabel(cellYear, month, day, locale)
    if (!entry || entry.N_TOTAL <= 0) {
      return t('begehungen.heatmapNoAscents', { date: dateText })
    }
    const details = formatRoleBreakdown(entry, roleLabels, (n) => formatCount(n, locale))
    const total = formatCount(entry.N_TOTAL, locale)
    return details
      ? t('begehungen.heatmapCellLabel', { date: dateText, total, details })
      : t('begehungen.heatmapCellSimple', { date: dateText, total })
  }

  return (
    <section className={styles.wrap} aria-label={t('begehungen.heatmapAria', { year })}>
      <div className={styles.scroll}>
        <div className={styles.grid}>
          <div className={styles.monthRow} style={colTemplate} aria-hidden="true">
            {grid.weeks.map((_, weekIdx) => {
              const m = monthAtWeek.get(weekIdx)
              return (
                <span key={weekIdx} className={styles.monthLabel}>
                  {m !== undefined ? formatMonthShort(m, locale) : ''}
                </span>
              )
            })}
          </div>

          <div className={styles.weekdayCol} aria-hidden="true">
            {[0, 1, 2, 3, 4, 5, 6].map((idx) => (
              <span key={idx}>{idx % 2 === 0 ? formatWeekdayShort(idx, locale) : ''}</span>
            ))}
          </div>

          <div className={styles.weeks} style={colTemplate}>
            {grid.weeks.map((week, wIdx) => (
              <div key={wIdx} className={styles.weekCol}>
                {week.map((cell, dIdx) => {
                  if (!cell.date || cell.month === undefined || cell.day === undefined) {
                    return <span key={dIdx} className={styles.pad} aria-hidden="true" />
                  }
                  const label = cellLabel(cell.year, cell.month, cell.day, cell.data)
                  const levelCls = LEVEL_CLASS[cell.level]
                  const noteCls = cell.data && cell.data.N_NOTIZEN > 0 ? ` ${styles.hasNote}` : ''
                  if (cell.count > 0) {
                    const m = cell.month
                    const d = cell.day
                    return (
                      <button
                        key={cell.date}
                        type="button"
                        data-date={cell.date}
                        data-level={cell.level}
                        className={`${styles.cell} ${levelCls} ${styles.active}${noteCls}`}
                        title={label}
                        aria-label={label}
                        onClick={() => onSelectDay(cell.year, m, d)}
                      />
                    )
                  }
                  return (
                    <span
                      key={cell.date}
                      data-date={cell.date}
                      data-level="0"
                      className={`${styles.cell} ${levelCls}`}
                      title={label}
                    />
                  )
                })}
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className={styles.legend} aria-hidden="true">
        <span>{t('begehungen.heatmapLess')}</span>
        {([0, 1, 2, 3, 4] as const).map((lvl) => (
          <span key={lvl} className={`${styles.cell} ${LEVEL_CLASS[lvl]}`} />
        ))}
        <span>{t('begehungen.heatmapMore')}</span>
      </div>
    </section>
  )
}
