// Framework-free parsers for URL search params. Invalid values fall back to "not set".
// Parsers return every key (possibly undefined) so invalid raw values are overridden, not kept.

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


export interface GebieteSearch {
  region?: number
  q?: string
}

export interface GebietSearch {
  gipfel?: number
  weg?: number
}

export type WegeViewMode = 'tree' | 'list' | 'map'
export type BegehungenViewMode = 'tree' | 'list'

export type HierarchyLevel = 'land' | 'region' | 'gebiet' | 'gruppe' | 'gipfel' | 'weg'

export type HierarchyNodeKey = `${HierarchyLevel}:${number}`

export interface ParsedNodeKey {
  level: HierarchyLevel
  id: number
}

const HIERARCHY_LEVELS: ReadonlySet<string> = new Set<HierarchyLevel>([
  'land',
  'region',
  'gebiet',
  'gruppe',
  'gipfel',
  'weg',
])

export function formatNodeKey(level: HierarchyLevel, id: number): HierarchyNodeKey {
  return `${level}:${id}`
}

export function parseNodeKey(value: unknown): ParsedNodeKey | undefined {
  if (typeof value !== 'string') return undefined
  const sep = value.indexOf(':')
  if (sep < 0) return undefined
  const level = value.slice(0, sep)
  if (!HIERARCHY_LEVELS.has(level)) return undefined
  const id = optInt(value.slice(sep + 1))
  if (id === undefined) return undefined
  return { level: level as HierarchyLevel, id }
}

export function optNodeKey(value: unknown): HierarchyNodeKey | undefined {
  const parsed = parseNodeKey(value)
  return parsed ? formatNodeKey(parsed.level, parsed.id) : undefined
}

export function optFlag(value: unknown): 1 | undefined {
  if (value === 1 || value === '1' || value === true || value === 'true') return 1
  return undefined
}

/** View mode for /wege; 'tree' is the default and is omitted from the URL. */
export function optWegeView(value: unknown): 'list' | 'map' | undefined {
  return value === 'list' || value === 'map' ? value : undefined
}

/** View mode for /begehungen; 'tree' is the default and is omitted from the URL. */
export function optBegehungenView(value: unknown): 'list' | undefined {
  return value === 'list' ? 'list' : undefined
}

export interface WegeSearch {
  land?: number
  region?: number
  gebiet?: number
  gruppe?: number
  gipfel?: number
  grdmin?: number
  grdmax?: number
  q?: string
  mine?: 1
  view?: 'list' | 'map'
  page?: number
  sel?: HierarchyNodeKey
  /** Legacy deep-link param; always normalized into `sel` and cleared. */
  weg?: undefined
}

export interface BegehungenSearch {
  person?: number
  jahr?: number
  all?: 1
  view?: 'list'
  page?: number
  beg?: number
}

export type PersonenSort = 'name' | 'count' | 'recent'

/** Sort mode for /personen; 'name' is the default and is omitted from the URL. */
export function optPersonenSort(value: unknown): 'count' | 'recent' | undefined {
  return value === 'count' || value === 'recent' ? value : undefined
}

export interface PersonenSearch {
  q?: string
  partners?: 1
  sort?: 'count' | 'recent'
  person?: number
  beg?: number
}

type Raw = Record<string, unknown>

export const parseGebieteSearch = (s: Raw): GebieteSearch =>
  ({ region: optInt(s.region), q: optText(s.q) })

export const parseGebietSearch = (s: Raw): GebietSearch => ({ gipfel: optInt(s.gipfel), weg: optInt(s.weg) })

export const parseWegeSearch = (s: Raw): WegeSearch => {
  const sel = optNodeKey(s.sel) ?? (() => {
    const legacyWeg = optInt(s.weg)
    return legacyWeg !== undefined ? formatNodeKey('weg', legacyWeg) : undefined
  })()
  return {
    land: optInt(s.land),
    region: optInt(s.region),
    gebiet: optInt(s.gebiet),
    gruppe: optInt(s.gruppe),
    gipfel: optInt(s.gipfel),
    grdmin: optInt(s.grdmin, 0),
    grdmax: optInt(s.grdmax, 0),
    q: optText(s.q),
    mine: optFlag(s.mine),
    view: optWegeView(s.view),
    page: optPage(s.page),
    sel,
    weg: undefined,
  }
}

export const parseBegehungenSearch = (s: Raw): BegehungenSearch => ({
  person: optInt(s.person),
  jahr: optInt(s.jahr),
  all: optFlag(s.all),
  view: optBegehungenView(s.view),
  page: optPage(s.page),
  beg: optInt(s.beg),
})

export const parsePersonenSearch = (s: Raw): PersonenSearch => ({
  q: optText(s.q),
  partners: optFlag(s.partners),
  sort: optPersonenSort(s.sort),
  person: optInt(s.person),
  beg: optInt(s.beg),
})
