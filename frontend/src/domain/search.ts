// Framework-free parsers for URL search params. Invalid values fall back to "not set".

export function optInt(value: unknown, min = 1): number | undefined {
  const n = typeof value === 'number' ? value : typeof value === 'string' && value.trim() !== '' ? Number(value) : NaN
  return Number.isInteger(n) && n >= min ? n : undefined
}

export function optText(value: unknown): string | undefined {
  if (typeof value === 'number') return String(value)
  if (typeof value !== 'string') return undefined
  const text = value.trim()
  return text === '' ? undefined : text
}

/** Page number; page 1 is the default and is not encoded in the URL. */
export function optPage(value: unknown): number | undefined {
  const page = optInt(value)
  return page === undefined || page === 1 ? undefined : page
}

/** Drop undefined entries so they don't appear in the URL. */
export function compact<T extends object>(obj: T): T {
  return Object.fromEntries(Object.entries(obj).filter(([, v]) => v !== undefined)) as T
}

export interface GebieteSearch {
  region?: number
  q?: string
}

export interface GebietSearch {
  gipfel?: number
  weg?: number
}

export interface WegeSearch {
  gebiet?: number
  grdmin?: number
  grdmax?: number
  q?: string
  page?: number
  weg?: number
}

export interface BegehungenSearch {
  person?: number
  jahr?: number
  page?: number
  beg?: number
}

type Raw = Record<string, unknown>

export const parseGebieteSearch = (s: Raw): GebieteSearch =>
  compact({ region: optInt(s.region), q: optText(s.q) })

export const parseGebietSearch = (s: Raw): GebietSearch => compact({ gipfel: optInt(s.gipfel), weg: optInt(s.weg) })

export const parseWegeSearch = (s: Raw): WegeSearch =>
  compact({
    gebiet: optInt(s.gebiet),
    grdmin: optInt(s.grdmin, 0),
    grdmax: optInt(s.grdmax, 0),
    q: optText(s.q),
    page: optPage(s.page),
    weg: optInt(s.weg),
  })

export const parseBegehungenSearch = (s: Raw): BegehungenSearch =>
  compact({ person: optInt(s.person), jahr: optInt(s.jahr), page: optPage(s.page), beg: optInt(s.beg) })
