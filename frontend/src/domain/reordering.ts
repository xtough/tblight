import type { ReorderRequest } from '../api/types.ts'
import { parseNodeKey, type ParsedNodeKey } from './search.ts'

type Key = string | number
export type PositionedItem =
  | { entity: 'regionen'; id: number; parentId: number | null }
  | { entity: 'gebiete' | 'wege' | 'seilschaft'; id: number; parentId: number }
  | { entity: 'gipfel'; id: number; parentId: number; gruppeId?: number | null }
  | { entity: 'begehungen'; id: number; datum: string }

export interface RelativeDrop {
  keys: Iterable<Key>
  target: { key: Key; dropPosition: 'before' | 'after' | 'on' }
}

export function positionedHierarchyItem(key: unknown, parent: ParsedNodeKey, areaId?: number): PositionedItem | null {
  const node = parseNodeKey(key)
  if (!node || !Number.isSafeInteger(node.id) || !Number.isSafeInteger(parent.id) || parent.id <= 0) return null
  if (node.level === 'region' && parent.level === 'land') return { entity: 'regionen', id: node.id, parentId: parent.id }
  if (node.level === 'gebiet' && parent.level === 'region') return { entity: 'gebiete', id: node.id, parentId: parent.id }
  if (node.level === 'weg' && parent.level === 'gipfel') return { entity: 'wege', id: node.id, parentId: parent.id }
  if (node.level === 'gipfel' && parent.level === 'gebiet') return { entity: 'gipfel', id: node.id, parentId: parent.id, gruppeId: null }
  if (node.level === 'gipfel' && parent.level === 'gruppe' && areaId !== undefined && Number.isSafeInteger(areaId) && areaId > 0) return { entity: 'gipfel', id: node.id, parentId: areaId, gruppeId: parent.id }
  return null
}

export function relativeReorderRequest(event: RelativeDrop, items: ReadonlyMap<Key, PositionedItem>): ReorderRequest | null {
  const keys = [...event.keys]
  if (keys.length !== 1 || event.target.dropPosition === 'on') return null
  const moved = items.get(keys[0]!)
  const anchor = items.get(event.target.key)
  if (!moved || !anchor || moved.entity !== anchor.entity || moved.id === anchor.id) return null
  if (![moved.id, anchor.id].every((id) => Number.isSafeInteger(id) && id > 0)) return null
  const basic = { id: moved.id, anchor_id: anchor.id, placement: event.target.dropPosition }
  if (moved.entity === 'begehungen' && anchor.entity === 'begehungen') {
    return moved.datum === anchor.datum ? { entity: 'begehungen', payload: { ...basic, datum: moved.datum } } : null
  }
  if (!('parentId' in moved) || !('parentId' in anchor) || moved.parentId !== anchor.parentId) return null
  if (moved.parentId !== null && (!Number.isSafeInteger(moved.parentId) || moved.parentId <= 0)) return null
  if (moved.entity === 'regionen') return { entity: 'regionen', payload: { ...basic, parent_id: moved.parentId } }
  if (moved.parentId === null) return null
  if (moved.entity === 'gipfel' && anchor.entity === 'gipfel') {
    const gruppeId = moved.gruppeId ?? null
    if (gruppeId !== (anchor.gruppeId ?? null) || (gruppeId !== null && (!Number.isSafeInteger(gruppeId) || gruppeId <= 0))) return null
    return { entity: 'gipfel', payload: { ...basic, parent_id: moved.parentId, gruppe_id: gruppeId } }
  }
  if (moved.entity === 'gebiete' || moved.entity === 'wege' || moved.entity === 'seilschaft') return { entity: moved.entity, payload: { ...basic, parent_id: moved.parentId } }
  return null
}

export function moveRelative<T>(items: readonly T[], key: (item: T) => Key, moved: Key, anchor: Key, placement: 'before' | 'after'): T[] | null {
  if (moved === anchor || items.filter((item) => key(item) === moved).length !== 1 || items.filter((item) => key(item) === anchor).length !== 1) return null
  const result = [...items]
  const source = result.findIndex((item) => key(item) === moved)
  const [item] = result.splice(source, 1)
  const target = result.findIndex((entry) => key(entry) === anchor)
  result.splice(target + (placement === 'after' ? 1 : 0), 0, item!)
  return result
}
