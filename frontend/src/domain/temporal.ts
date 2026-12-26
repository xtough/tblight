import type { RoleSplitCounts } from '../api/types.ts'

export type TemporalLevel = 'year' | 'month' | 'day'

export type TemporalSelection =
  | { level: 'year'; year: number }
  | { level: 'month'; year: number; month: number }
  | { level: 'day'; year: number; month: number; day: number }

export type TemporalNodeKey = `year:${number}` | `month:${string}` | `day:${string}`

export interface TemporalBreadcrumbSegment {
  level: 'root' | TemporalLevel
  key: string
  label: string
  active: boolean
  selection?: TemporalSelection
}

export function pad2(n: number): string {
  return String(n).padStart(2, '0')
}

export function formatIsoDate(year: number, month: number, day: number): string {
  return `${String(year).padStart(4, '0')}-${pad2(month)}-${pad2(day)}`
}

export function isValidCalendarDate(year: number, month: number, day: number): boolean {
  if (!Number.isInteger(year) || year < 1 || year > 9999) return false
  if (!Number.isInteger(month) || month < 1 || month > 12) return false
  if (!Number.isInteger(day) || day < 1 || day > 31) return false
  const dt = new Date(Date.UTC(year, month - 1, day))
  return dt.getUTCFullYear() === year && dt.getUTCMonth() === month - 1 && dt.getUTCDate() === day
}

function parseStrictInt(raw: string | undefined): number | undefined {
  if (raw === undefined || !/^\d+$/.test(raw)) return undefined
  const n = Number(raw)
  return Number.isSafeInteger(n) ? n : undefined
}

export type ParsedTemporalRoute =
  | { valid: true; selection: TemporalSelection | undefined }
  | { valid: false }

export function parseTemporalParams(raw: {
  year?: string
  month?: string
  day?: string
}): ParsedTemporalRoute {
  if (raw.year === undefined) {
    if (raw.month !== undefined || raw.day !== undefined) return { valid: false }
    return { valid: true, selection: undefined }
  }
  const year = parseStrictInt(raw.year)
  if (year === undefined || year < 1 || year > 9999) return { valid: false }

  if (raw.month === undefined) {
    if (raw.day !== undefined) return { valid: false }
    return { valid: true, selection: { level: 'year', year } }
  }
  const month = parseStrictInt(raw.month)
  if (month === undefined || month < 1 || month > 12) return { valid: false }

  if (raw.day === undefined) {
    return { valid: true, selection: { level: 'month', year, month } }
  }
  const day = parseStrictInt(raw.day)
  if (day === undefined || !isValidCalendarDate(year, month, day)) return { valid: false }

  return { valid: true, selection: { level: 'day', year, month, day } }
}

export function temporalPath(sel: TemporalSelection | undefined): string {
  if (!sel) return '/begehungen'
  if (sel.level === 'year') return `/begehungen/${sel.year}`
  if (sel.level === 'month') return `/begehungen/${sel.year}/${pad2(sel.month)}`
  return `/begehungen/${sel.year}/${pad2(sel.month)}/${pad2(sel.day)}`
}

export function temporalNodeKey(sel: TemporalSelection): TemporalNodeKey {
  if (sel.level === 'year') return `year:${sel.year}`
  if (sel.level === 'month') return `month:${sel.year}-${pad2(sel.month)}`
  return `day:${formatIsoDate(sel.year, sel.month, sel.day)}`
}

export function parseTemporalNodeKey(key: string): TemporalSelection | undefined {
  const sep = key.indexOf(':')
  if (sep < 0) return undefined
  const level = key.slice(0, sep)
  const rest = key.slice(sep + 1)
  if (level === 'year') {
    const res = parseTemporalParams({ year: rest })
    return res.valid ? res.selection : undefined
  }
  if (level === 'month') {
    const [y, m] = rest.split('-')
    const res = parseTemporalParams({ year: y, month: m })
    return res.valid && res.selection?.level === 'month' ? res.selection : undefined
  }
  if (level === 'day') {
    const [y, m, d] = rest.split('-')
    const res = parseTemporalParams({ year: y, month: m, day: d })
    return res.valid && res.selection?.level === 'day' ? res.selection : undefined
  }
  return undefined
}

export function temporalAncestorKeys(sel: TemporalSelection | undefined): TemporalNodeKey[] {
  if (!sel) return []
  if (sel.level === 'year') return []
  if (sel.level === 'month') return [`year:${sel.year}`]
  return [`year:${sel.year}`, `month:${sel.year}-${pad2(sel.month)}`]
}

export function formatMonthName(month: number, locale: string): string {
  const dt = new Date(Date.UTC(2024, month - 1, 1))
  return new Intl.DateTimeFormat(locale, { month: 'long', timeZone: 'UTC' }).format(dt)
}

export function formatMonthShort(month: number, locale: string): string {
  const dt = new Date(Date.UTC(2024, month - 1, 1))
  return new Intl.DateTimeFormat(locale, { month: 'short', timeZone: 'UTC' }).format(dt)
}

/** 0 = Monday .. 6 = Sunday (2024-01-01 was a Monday). */
export function formatWeekdayShort(mondayZeroIndex: number, locale: string): string {
  const dt = new Date(Date.UTC(2024, 0, 1 + mondayZeroIndex))
  return new Intl.DateTimeFormat(locale, { weekday: 'short', timeZone: 'UTC' }).format(dt)
}

export function formatDayLabel(year: number, month: number, day: number, locale: string): string {
  const dt = new Date(Date.UTC(year, month - 1, day))
  return new Intl.DateTimeFormat(locale, {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(dt)
}

export function formatDayShort(year: number, month: number, day: number, locale: string): string {
  const dt = new Date(Date.UTC(year, month - 1, day))
  return new Intl.DateTimeFormat(locale, {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    timeZone: 'UTC',
  }).format(dt)
}

export function buildTemporalBreadcrumb(
  rootLabel: string,
  sel: TemporalSelection | undefined,
  locale: string,
): TemporalBreadcrumbSegment[] {
  const segments: TemporalBreadcrumbSegment[] = [
    { level: 'root', key: 'root', label: rootLabel, active: sel === undefined },
  ]
  if (!sel) return segments

  segments.push({
    level: 'year',
    key: `year:${sel.year}`,
    label: String(sel.year),
    active: sel.level === 'year',
    selection: { level: 'year', year: sel.year },
  })

  if (sel.level === 'month' || sel.level === 'day') {
    segments.push({
      level: 'month',
      key: `month:${sel.year}-${pad2(sel.month)}`,
      label: formatMonthName(sel.month, locale),
      active: sel.level === 'month',
      selection: { level: 'month', year: sel.year, month: sel.month },
    })
  }

  if (sel.level === 'day') {
    segments.push({
      level: 'day',
      key: `day:${formatIsoDate(sel.year, sel.month, sel.day)}`,
      label: formatDayLabel(sel.year, sel.month, sel.day, locale),
      active: true,
      selection: sel,
    })
  }

  return segments
}

export function formatRoleBreakdown(
  counts: RoleSplitCounts,
  labels: { lead: string; follow: string; attempt: string; other: string },
  formatNumber: (n: number) => string = (n) => String(n),
): string {
  const parts: string[] = []
  if (counts.N_LEAD > 0) parts.push(`${formatNumber(counts.N_LEAD)} ${labels.lead}`)
  if (counts.N_FOLLOW > 0) parts.push(`${formatNumber(counts.N_FOLLOW)} ${labels.follow}`)
  if (counts.N_ATTEMPTS > 0) parts.push(`${formatNumber(counts.N_ATTEMPTS)} ${labels.attempt}`)
  if (counts.N_OTHER > 0) parts.push(`${formatNumber(counts.N_OTHER)} ${labels.other}`)
  return parts.join(' · ')
}
