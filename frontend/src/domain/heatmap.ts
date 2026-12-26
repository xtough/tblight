import type { YearHeatmapDay } from '../api/types.ts'
import { formatIsoDate } from './temporal.ts'

export type HeatmapLevel = 0 | 1 | 2 | 3 | 4

export interface HeatmapCell {
  date: string | null
  year: number
  month?: number
  day?: number
  count: number
  level: HeatmapLevel
  data?: YearHeatmapDay
}

export interface HeatmapMonthLabel {
  month: number
  weekIndex: number
}

export interface YearHeatmapGrid {
  year: number
  weeks: HeatmapCell[][]
  monthLabels: HeatmapMonthLabel[]
  maxCount: number
}

/** Map a daily ascent count to a 0..4 intensity bucket. */
export function heatmapIntensityLevel(count: number, maxCount: number): HeatmapLevel {
  if (count <= 0 || maxCount <= 0) return 0
  if (maxCount <= 4) return Math.min(4, count) as HeatmapLevel
  return Math.min(4, Math.max(1, Math.ceil((count / maxCount) * 4))) as HeatmapLevel
}

/**
 * Build a Monday-first (7 rows x 52/53 week columns) GitHub-style calendar grid
 * covering Jan 1 through Dec 31 of `year` in UTC (timezone-independent).
 */
export function buildYearHeatmap(year: number, days: YearHeatmapDay[]): YearHeatmapGrid {
  const byDate = new Map<string, YearHeatmapDay>()
  let maxCount = 0
  for (const d of days) {
    byDate.set(d.DATUM, d)
    if (d.N_TOTAL > maxCount) maxCount = d.N_TOTAL
  }

  const jan1 = new Date(Date.UTC(year, 0, 1))
  const dec31 = new Date(Date.UTC(year, 11, 31))
  const leadingPad = (jan1.getUTCDay() + 6) % 7 // Monday = 0 .. Sunday = 6

  const cells: HeatmapCell[] = []
  for (let i = 0; i < leadingPad; i++) {
    cells.push({ date: null, year, count: 0, level: 0 })
  }

  const monthLabels: HeatmapMonthLabel[] = []
  const cursor = new Date(jan1.getTime())
  while (cursor.getTime() <= dec31.getTime()) {
    const month = cursor.getUTCMonth() + 1
    const day = cursor.getUTCDate()
    const iso = formatIsoDate(year, month, day)
    const entry = byDate.get(iso)
    const count = entry?.N_TOTAL ?? 0

    if (day === 1) {
      monthLabels.push({ month, weekIndex: Math.floor(cells.length / 7) })
    }

    cells.push({
      date: iso,
      year,
      month,
      day,
      count,
      level: heatmapIntensityLevel(count, maxCount),
      data: entry,
    })

    cursor.setUTCDate(cursor.getUTCDate() + 1)
  }

  while (cells.length % 7 !== 0) {
    cells.push({ date: null, year, count: 0, level: 0 })
  }

  const weeks: HeatmapCell[][] = []
  for (let i = 0; i < cells.length; i += 7) {
    weeks.push(cells.slice(i, i + 7))
  }

  return { year, weeks, monthLabels, maxCount }
}
