import {
  formatNodeKey,
  type HierarchyLevel,
  type HierarchyNodeKey,
  type ParsedNodeKey,
  type WegeSearch,
} from './search.ts'

export interface HierarchyPathSource {
  landId?: number | null
  landName?: string | null
  regionId?: number | null
  regionName?: string | null
  gebietId?: number | null
  gebietName?: string | null
  gruppeId?: number | null
  gruppeName?: string | null
  gipfelId?: number | null
  gipfelName?: string | null
  wegId?: number | null
  wegName?: string | null
}

export interface BreadcrumbSegment {
  level: 'root' | HierarchyLevel
  id?: number
  key?: HierarchyNodeKey
  label: string
  active: boolean
}

const LEVEL_RANK: Record<HierarchyLevel, number> = {
  land: 0,
  region: 1,
  gebiet: 2,
  gruppe: 3,
  gipfel: 4,
  weg: 5,
}

export function buildBreadcrumbSegments(
  rootLabel: string,
  path: HierarchyPathSource,
): BreadcrumbSegment[] {
  const entries: { level: HierarchyLevel; id: number; label: string }[] = []

  const push = (level: HierarchyLevel, id: number | null | undefined, name: string | null | undefined) => {
    if (typeof id === 'number' && Number.isInteger(id) && id > 0) {
      const text = name?.trim()
      entries.push({ level, id, label: text && text.length > 0 ? text : `#${id}` })
    }
  }

  push('land', path.landId, path.landName)
  push('region', path.regionId, path.regionName)
  push('gebiet', path.gebietId, path.gebietName)
  push('gruppe', path.gruppeId, path.gruppeName)
  push('gipfel', path.gipfelId, path.gipfelName)
  push('weg', path.wegId, path.wegName)

  const segments: BreadcrumbSegment[] = [
    { level: 'root', label: rootLabel, active: entries.length === 0 },
    ...entries.map((entry, idx) => ({
      level: entry.level,
      id: entry.id,
      key: formatNodeKey(entry.level, entry.id),
      label: entry.label,
      active: idx === entries.length - 1,
    })),
  ]

  return segments
}

/**
 * Returns branch keys (`land:*` .. `gipfel:*`) that should be expanded in the tree
 * to reveal either active geographic filters or the currently selected node.
 */
export function ancestorExpandedKeys(
  path: HierarchyPathSource,
  selected?: ParsedNodeKey,
): HierarchyNodeKey[] {
  const keys: HierarchyNodeKey[] = []
  const selectedRank = selected ? LEVEL_RANK[selected.level] : Number.POSITIVE_INFINITY

  const maybeAdd = (level: Exclude<HierarchyLevel, 'weg'>, id: number | null | undefined) => {
    if (typeof id !== 'number' || !Number.isInteger(id) || id <= 0) return
    if (LEVEL_RANK[level] < selectedRank) {
      keys.push(formatNodeKey(level, id))
    }
  }

  maybeAdd('land', path.landId)
  maybeAdd('region', path.regionId)
  maybeAdd('gebiet', path.gebietId)
  maybeAdd('gruppe', path.gruppeId)
  maybeAdd('gipfel', path.gipfelId)

  return keys
}

/**
 * Computes the next `/wege` search state when clicking a breadcrumb segment.
 * Clicking `root` clears geographic filters and selection; clicking an ancestor
 * selects it and clears strictly deeper geographic filters.
 */
export function searchForBreadcrumbClick(prev: WegeSearch, segment: BreadcrumbSegment): WegeSearch {
  if (segment.level === 'root') {
    return {
      ...prev,
      land: undefined,
      region: undefined,
      gebiet: undefined,
      gruppe: undefined,
      gipfel: undefined,
      sel: undefined,
      page: undefined,
    }
  }

  const rank = LEVEL_RANK[segment.level]
  return {
    ...prev,
    region: rank < LEVEL_RANK.region ? undefined : prev.region,
    gebiet: rank < LEVEL_RANK.gebiet ? undefined : prev.gebiet,
    gruppe: rank < LEVEL_RANK.gruppe ? undefined : prev.gruppe,
    gipfel: rank < LEVEL_RANK.gipfel ? undefined : prev.gipfel,
    sel: segment.key,
    page: undefined,
  }
}
