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
