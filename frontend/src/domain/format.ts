import type { MessageKey } from '../i18n/de.ts'

export const DASH = '–'

export function orDash(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return DASH
  const text = String(value).trim()
  return text === '' ? DASH : text
}

/** Display text of a grade: the human-readable string, else the numeric index, else null. */
export function gradeLabel(grdx: number | null | undefined, text: string | null | undefined): string | null {
  if (text && text.trim() !== '') return text.trim()
  if (grdx !== null && grdx !== undefined && grdx !== 0) return String(grdx)
  return null
}

/** Combine optional Saxon jump grade (GRDSP) and base grade: "2 / II", "3", "VIIb", or null. */
export function formatRouteGradeText(parts: {
  grdx?: number | null
  gradText?: string | null
  grdspText?: string | null
}): string | null {
  const jump = parts.grdspText?.trim() || null
  const base = gradeLabel(parts.grdx, parts.gradText)
  if (jump && base) return `${jump} / ${base}`
  return jump ?? base
}

/** Return trimmed GRDO when non-empty and distinct from the primary Saxon grade text. */
export function originalGradeSuffix(
  grdo: string | null | undefined,
  primaryGrade: string | null | undefined,
): string | null {
  const orig = grdo?.trim() || null
  if (!orig) return null
  if (primaryGrade && orig === primaryGrade.trim()) return null
  return orig
}

/** Compact single-line summary for a Standardführer (Heini) or Kompaktführer (KKF) entry, or null if empty. */
export function formatGuidebookSummary(entry: {
  warning?: string | null
  ratingText?: string | null
  classic?: boolean | null
  gradText?: string | null
  gradOuText?: string | null
  gradRpText?: string | null
  grdspText?: string | null
  classicLabel?: string
}): string | null {
  const tokens: string[] = []
  if (entry.warning === 'T') tokens.push('!')
  const rating = entry.ratingText?.trim() || null
  if (rating) {
    tokens.push(entry.classic && entry.classicLabel ? `${rating} (${entry.classicLabel})` : rating)
  }
  const gradeParts: string[] = []
  const base = formatRouteGradeText({ gradText: entry.gradText, grdspText: entry.grdspText })
  if (base) gradeParts.push(base)
  if (entry.gradOuText?.trim()) gradeParts.push(`(${entry.gradOuText.trim()})`)
  if (entry.gradRpText?.trim()) gradeParts.push(`RP ${entry.gradRpText.trim()}`)
  if (gradeParts.length > 0) tokens.push(gradeParts.join(' '))
  return tokens.length > 0 ? tokens.join(' · ') : null
}

const QUALITY: Record<string, [symbol: string, key: MessageKey]> = {
  '-2': ['--', 'quality.veryPoor'],
  '-1': ['-', 'quality.poor'],
  '0': ['~', 'quality.average'],
  '1': ['★', 'quality.good'],
  '2': ['★★', 'quality.veryGood'],
  '3': ['★★★', 'quality.outstanding'],
}

/** Compact TB6 quality symbol (WEGE.QW, matching table Q), or a dash when unset. */
export function qualitySymbol(qw: number | null | undefined): string {
  if (qw === null || qw === undefined) return DASH
  const known = QUALITY[String(qw)]
  return known ? known[0] : String(qw)
}

/** Route quality (WEGE.QW) label in the UI language; unknown values are shown as-is. */
export function qualityLabel(qw: number | null | undefined, t: (key: MessageKey) => string): string {
  if (qw === null || qw === undefined) return DASH
  const known = QUALITY[String(qw)]
  return known ? `${known[0]} ${t(known[1])}` : String(qw)
}

/** Split a comma-separated tag list (as returned by GROUP_CONCAT) into trimmed, non-empty tags. */
export function splitTags(list: string | null | undefined): string[] {
  if (!list) return []
  return list
    .split(',')
    .map((tag) => tag.trim())
    .filter(Boolean)
}

export function personName(vorname: string | null | undefined, name: string | null | undefined): string {
  return [vorname, name]
    .map((part) => part?.trim())
    .filter(Boolean)
    .join(' ')
}

/** Year part of an ISO date (YYYY-MM-DD...), or a dash. */
export function yearOf(datum: string | null | undefined): string {
  if (!datum || datum.length < 4) return DASH
  return datum.slice(0, 4)
}

/** Count with the digit grouping of the given BCP 47 locale. */
export function formatCount(n: number, locale: string): string {
  return n.toLocaleString(locale)
}

/** Human-readable binary byte size formatted in the given BCP 47 locale. */
export function formatBytes(bytes: number | null | undefined, locale: string): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes)) return DASH
  if (bytes < 1024) return `${bytes.toLocaleString(locale)} B`
  const units = ['KiB', 'MiB', 'GiB'] as const
  let value = bytes / 1024
  let idx = 0
  while (value >= 1024 && idx < units.length - 1) {
    value /= 1024
    idx += 1
  }
  const formatted = value.toLocaleString(locale, { maximumFractionDigits: 1, minimumFractionDigits: value < 10 ? 1 : 0 })
  return `${formatted} ${units[idx]}`
}

/** Format an ISO-8601 UTC timestamp for display in the active locale, or a dash. */
export function formatTimestamp(iso: string | null | undefined, locale: string): string {
  if (!iso) return DASH
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })
}

/** Recurring TB6 seasonal bounds use one-based days in a fixed non-leap year. */
export function formatRecurringDay(day: number | null | undefined, locale: string): string | null {
  if (day == null || !Number.isInteger(day) || day < 1 || day > 365) return null
  return new Intl.DateTimeFormat(locale, { day: 'numeric', month: 'long', timeZone: 'UTC' })
    .format(new Date(Date.UTC(2001, 0, day)))
}

export function formatRecurringInterval(
  start: number | null | undefined,
  end: number | null | undefined,
  locale: string,
  labels: { from: string; to: string },
): string | null {
  const from = formatRecurringDay(start, locale)
  const to = formatRecurringDay(end, locale)
  if (from && to) return `${from} – ${to}`
  if (from) return `${labels.from} ${from}`
  if (to) return `${labels.to} ${to}`
  return null
}

export function formatAscentDate(
  datum: string | null | undefined,
  du: string | null | undefined,
  duText: string | null | undefined,
  uncertainLabel: string,
): string {
  if (du !== 'T') return orDash(datum)
  if (duText?.trim()) return duText
  return `${orDash(datum)} · ${uncertainLabel}`
}

export function formatCoordinate(value: number | null | undefined, locale: string): string | null {
  if (value == null || !Number.isFinite(value)) return null
  return value.toLocaleString(locale, { maximumFractionDigits: 8, useGrouping: false })
}
