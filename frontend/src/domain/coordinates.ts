// Framework-free WGS84 guidebook coordinate parser and formatter (DD, DDM, DMS).

export type CoordinateFormat = 'DD' | 'DDM' | 'DMS'

export type CoordinateParseErrorCode =
  | 'invalid_format'
  | 'ambiguous_commas'
  | 'contradictory_sign'
  | 'duplicate_axis'
  | 'minutes_out_of_range'
  | 'seconds_out_of_range'
  | 'latitude_out_of_range'
  | 'longitude_out_of_range'

export type CoordinateParseResult =
  | { status: 'empty'; lat: null; lon: null }
  | { status: 'valid'; lat: number; lon: number; format: CoordinateFormat }
  | { status: 'invalid'; error: CoordinateParseErrorCode }

type Axis = 'lat' | 'lon'

interface ParsedComponent {
  value: number
  axis: Axis | null
  format: CoordinateFormat
}

type ComponentResult =
  | { ok: true; component: ParsedComponent }
  | { ok: false; error: CoordinateParseErrorCode }

function normalizeInput(raw: string): string {
  return raw
    .replaceAll('\u2212', '-') // Unicode minus
    .replaceAll('\u2013', '-') // En dash
    .replace(/[\u00BA\u02DA]/g, '°') // Masculine ordinal / ring above
    .replace(/''/g, '"')
    .replace(/[\u2033\u201C\u201D]/g, '"') // Double prime / curly double quotes
    .replace(/[\u2032\u2018\u2019]/g, "'") // Prime / curly single quotes
    .replace(/\s+/g, ' ')
    .trim()
}

function parseDecimal(raw: string): number {
  return Number(raw.replace(',', '.'))
}

function roundCoord(value: number): number {
  const rounded = Number(value.toFixed(7))
  return Object.is(rounded, -0) ? 0 : rounded
}

function parseHemisphere(ch: string): { axis: Axis; sign: 1 | -1 } | null {
  switch (ch.toUpperCase()) {
    case 'N':
      return { axis: 'lat', sign: 1 }
    case 'S':
      return { axis: 'lat', sign: -1 }
    case 'E':
    case 'O':
      return { axis: 'lon', sign: 1 }
    case 'W':
      return { axis: 'lon', sign: -1 }
    default:
      return null
  }
}

function parseSingleComponent(raw: string): ComponentResult {
  let s = raw.trim()
  if (!s) return { ok: false, error: 'invalid_format' }

  let hemiChar: string | null = null
  const prefixMatch = /^([NSEWO])\s*(?=[+-]?\d)/i.exec(s)
  if (prefixMatch?.[1]) {
    hemiChar = prefixMatch[1]
    s = s.slice(prefixMatch[0].length).trim()
  }

  const suffixMatch = /([NSEWO])$/i.exec(s)
  if (suffixMatch?.[1]) {
    if (hemiChar !== null) return { ok: false, error: 'invalid_format' }
    hemiChar = suffixMatch[1]
    s = s.slice(0, -1).trim()
  }

  let explicitSign: 1 | -1 | null = null
  if (s.startsWith('-')) {
    explicitSign = -1
    s = s.slice(1).trim()
  } else if (s.startsWith('+')) {
    explicitSign = 1
    s = s.slice(1).trim()
  }

  if (explicitSign !== null && hemiChar !== null) {
    return { ok: false, error: 'contradictory_sign' }
  }

  // DMS: deg° min' sec" (or whitespace-separated 3 parts)
  const dms =
    /^(\d+)\s*°\s*(\d+)\s*'\s*(\d+(?:[.,]\d+)?)\s*"?$/.exec(s) ??
    /^(\d+)\s*°?\s+(\d+)\s*'?\s+(\d+(?:[.,]\d+)?)\s*"?$/.exec(s)
  if (dms?.[1] && dms[2] && dms[3]) {
    const deg = Number(dms[1])
    const min = Number(dms[2])
    const sec = parseDecimal(dms[3])
    if (!Number.isFinite(deg) || !Number.isFinite(min) || !Number.isFinite(sec)) {
      return { ok: false, error: 'invalid_format' }
    }
    if (min < 0 || min >= 60) return { ok: false, error: 'minutes_out_of_range' }
    if (sec < 0 || sec >= 60) return { ok: false, error: 'seconds_out_of_range' }
    return finishComponent(deg + min / 60 + sec / 3600, hemiChar, explicitSign, 'DMS')
  }

  // DDM: deg° min.mmm' (or whitespace-separated 2 parts)
  const ddm =
    /^(\d+)\s*°\s*(\d+(?:[.,]\d+)?)\s*'?$/.exec(s) ??
    /^(\d+)\s*°?\s+(\d+(?:[.,]\d+)?)\s*'?$/.exec(s)
  if (ddm?.[1] && ddm[2]) {
    const deg = Number(ddm[1])
    const min = parseDecimal(ddm[2])
    if (!Number.isFinite(deg) || !Number.isFinite(min)) {
      return { ok: false, error: 'invalid_format' }
    }
    if (min < 0 || min >= 60) return { ok: false, error: 'minutes_out_of_range' }
    return finishComponent(deg + min / 60, hemiChar, explicitSign, 'DDM')
  }

  // DD: deg.ddd°
  const dd = /^(\d+(?:[.,]\d+)?)\s*°?$/.exec(s)
  if (dd?.[1]) {
    const deg = parseDecimal(dd[1])
    if (!Number.isFinite(deg)) return { ok: false, error: 'invalid_format' }
    return finishComponent(deg, hemiChar, explicitSign, 'DD')
  }

  return { ok: false, error: 'invalid_format' }
}

function finishComponent(
  magnitude: number,
  hemiChar: string | null,
  explicitSign: 1 | -1 | null,
  format: CoordinateFormat,
): ComponentResult {
  const hemi = hemiChar ? parseHemisphere(hemiChar) : null
  const sign = hemi ? hemi.sign : (explicitSign ?? 1)
  return {
    ok: true,
    component: {
      value: roundCoord(sign * magnitude),
      axis: hemi ? hemi.axis : null,
      format,
    },
  }
}

function splitCoordinatePair(normalized: string): { parts: [string, string] } | { error: CoordinateParseErrorCode } {
  // 1. Explicit unambiguous pair separators: ';', '/', '|'
  if (/[;/|]/.test(normalized)) {
    const parts = normalized.split(/[;/|]/).map((p) => p.trim())
    if (parts.length !== 2 || !parts[0] || !parts[1]) {
      return { error: 'invalid_format' }
    }
    return { parts: [parts[0], parts[1]] }
  }

  // 2. Comma handling: distinguish decimal commas (\d,\d without dot decimals) from pair separator commas
  const hasDotDecimal = /\d\.\d/.test(normalized)
  const hasDecimalComma = !hasDotDecimal && /\d,\d/.test(normalized)
  if (hasDecimalComma) {
    // Allow a single unambiguous separator comma only when immediately after a hemisphere letter (e.g. "N, ")
    const afterHemi = /^(.+?[NSEWO])\s*,\s*(.+)$/i.exec(normalized)
    if (afterHemi?.[1] && afterHemi[2]) {
      return { parts: [afterHemi[1].trim(), afterHemi[2].trim()] }
    }
    // Any other non-decimal comma alongside decimal commas (e.g. "50,91639, 14,22167") is ambiguous
    const withoutDecimalCommas = normalized.replace(/(?<=\d),(?=\d)/g, '.')
    if (withoutDecimalCommas.includes(',')) {
      return { error: 'ambiguous_commas' }
    }
  } else if (normalized.includes(',')) {
    const parts = normalized.split(',').map((p) => p.trim())
    if (parts.length !== 2 || !parts[0] || !parts[1]) {
      return { error: parts.length > 2 ? 'ambiguous_commas' : 'invalid_format' }
    }
    return { parts: [parts[0], parts[1]] }
  }

  // 3. Hemisphere-delimited pair without explicit comma/semicolon
  // 3a. Suffix hemispheres: "<part1><H1> <part2><H2>"
  const suffixSplit = /^(.+?[NSEWO])\s+(.+?[NSEWO])$/i.exec(normalized)
  if (suffixSplit?.[1] && suffixSplit[2]) {
    return { parts: [suffixSplit[1].trim(), suffixSplit[2].trim()] }
  }
  // 3b. Prefix hemispheres: "<H1><part1> <H2><part2>" (including tightly joined "N50.9E14.2")
  const prefixSplit = /^([NSEWO]\s*[+-]?\d[^NSEWO]*?)\s*([NSEWO]\s*[+-]?\d.*)$/i.exec(normalized)
  if (prefixSplit?.[1] && prefixSplit[2]) {
    return { parts: [prefixSplit[1].trim(), prefixSplit[2].trim()] }
  }
  // 3c. Mixed hemisphere: first has suffix H, second has prefix H or none
  const firstSuffixSplit = /^(.+?[\d°'"]\s*[NSEWO])\s+(.+)$/i.exec(normalized)
  if (firstSuffixSplit?.[1] && firstSuffixSplit[2]) {
    return { parts: [firstSuffixSplit[1].trim(), firstSuffixSplit[2].trim()] }
  }
  // 3d. Second has prefix H: "<part1> <H2><part2>"
  const secondPrefixSplit = /^([^NSEWO]+?)\s+([NSEWO]\s*[+-]?\d.*)$/i.exec(normalized)
  if (secondPrefixSplit?.[1] && secondPrefixSplit[2]) {
    return { parts: [secondPrefixSplit[1].trim(), secondPrefixSplit[2].trim()] }
  }

  // 4. Pure whitespace-separated tokens (2 = DD, 4 = DDM, 6 = DMS)
  const tokens = normalized.split(' ').filter(Boolean)
  if (tokens.length === 2 || tokens.length === 4 || tokens.length === 6) {
    const mid = tokens.length / 2
    return {
      parts: [tokens.slice(0, mid).join(' '), tokens.slice(mid).join(' ')],
    }
  }

  return { error: 'invalid_format' }
}

/**
 * Parse a WGS84 latitude/longitude coordinate string in DD, DDM, or DMS format.
 * Empty/whitespace strings return `{ status: 'empty', lat: null, lon: null }`.
 */
export function parseCoordinates(input: string): CoordinateParseResult {
  const normalized = normalizeInput(input)
  if (!normalized) {
    return { status: 'empty', lat: null, lon: null }
  }

  const split = splitCoordinatePair(normalized)
  if ('error' in split) {
    return { status: 'invalid', error: split.error }
  }

  const first = parseSingleComponent(split.parts[0])
  if (!first.ok) return { status: 'invalid', error: first.error }

  const second = parseSingleComponent(split.parts[1])
  if (!second.ok) return { status: 'invalid', error: second.error }

  const a = first.component
  const b = second.component

  let lat: number
  let lon: number
  if (a.axis !== null && b.axis !== null) {
    if (a.axis === b.axis) {
      return { status: 'invalid', error: 'duplicate_axis' }
    }
    lat = a.axis === 'lat' ? a.value : b.value
    lon = a.axis === 'lon' ? a.value : b.value
  } else if (a.axis === 'lon' && b.axis === null) {
    lat = b.value
    lon = a.value
  } else if (a.axis === null && b.axis === 'lat') {
    lat = b.value
    lon = a.value
  } else {
    lat = a.value
    lon = b.value
  }

  if (!Number.isFinite(lat) || lat < -90 || lat > 90) {
    return { status: 'invalid', error: 'latitude_out_of_range' }
  }
  if (!Number.isFinite(lon) || lon < -180 || lon > 180) {
    return { status: 'invalid', error: 'longitude_out_of_range' }
  }

  const format: CoordinateFormat =
    a.format === 'DMS' || b.format === 'DMS'
      ? 'DMS'
      : a.format === 'DDM' || b.format === 'DDM'
        ? 'DDM'
        : 'DD'

  return { status: 'valid', lat, lon, format }
}

export function isValidWgs84(
  lat: number | null | undefined,
  lon: number | null | undefined,
): boolean {
  return (
    typeof lat === 'number' &&
    typeof lon === 'number' &&
    Number.isFinite(lat) &&
    Number.isFinite(lon) &&
    lat >= -90 &&
    lat <= 90 &&
    lon >= -180 &&
    lon <= 180
  )
}

/** Format a WGS84 decimal-degree pair as `"50.916390, 14.221670"`. */
export function formatWgs84(lat: number, lon: number, decimals = 6): string {
  const safeLat = Object.is(lat, -0) ? 0 : lat
  const safeLon = Object.is(lon, -0) ? 0 : lon
  return `${safeLat.toFixed(decimals)}, ${safeLon.toFixed(decimals)}`
}

/** Format nullable stored coordinates for editor input initialization (preserving valid 0). */
export function formatWgs84OrEmpty(
  lat: number | null | undefined,
  lon: number | null | undefined,
  decimals = 6,
): string {
  if (!isValidWgs84(lat, lon)) return ''
  return formatWgs84(lat as number, lon as number, decimals)
}
