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

const QUALITY_LABELS: Record<string, string> = {
  '-2': '★☆☆☆ sehr schlecht',
  '-1': '★★☆☆ schlecht',
  '0': '★★★☆ mittel',
  '1': '★★★☆ gut',
  '2': '★★★★ sehr gut',
  '3': '✦ herausragend',
}

/** Route quality (WEGE.QW) label; unknown values are shown as-is. */
export function qualityLabel(qw: number | null | undefined): string {
  if (qw === null || qw === undefined) return DASH
  return QUALITY_LABELS[String(qw)] ?? String(qw)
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

export function formatCount(n: number): string {
  return n.toLocaleString('de-DE')
}
