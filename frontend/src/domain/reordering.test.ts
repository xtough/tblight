import { describe, expect, it } from 'vitest'
import { moveRelative, positionedHierarchyItem, relativeReorderRequest, type PositionedItem } from './reordering.ts'

describe('hierarchy reorder identities', () => {
  it('resolves positioned node scopes and omits country/group ordering', () => {
    expect(positionedHierarchyItem('region:2', { level: 'land', id: 1 })).toEqual({ entity: 'regionen', id: 2, parentId: 1 })
    expect(positionedHierarchyItem('gebiet:2', { level: 'region', id: 1 })).toEqual({ entity: 'gebiete', id: 2, parentId: 1 })
    expect(positionedHierarchyItem('weg:2', { level: 'gipfel', id: 1 })).toEqual({ entity: 'wege', id: 2, parentId: 1 })
    expect(positionedHierarchyItem('gipfel:2', { level: 'gebiet', id: 1 })).toEqual({ entity: 'gipfel', id: 2, parentId: 1, gruppeId: null })
    expect(positionedHierarchyItem('gipfel:2', { level: 'gruppe', id: 4 }, 1)).toEqual({ entity: 'gipfel', id: 2, parentId: 1, gruppeId: 4 })
    expect(positionedHierarchyItem('land:2', { level: 'land', id: 1 })).toBeNull()
    expect(positionedHierarchyItem('gruppe:2', { level: 'gebiet', id: 1 })).toBeNull()
    expect(positionedHierarchyItem('gipfel:2', { level: 'gruppe', id: 4 })).toBeNull()
    expect(positionedHierarchyItem('weg:2', { level: 'region', id: 1 })).toBeNull()
  })
})

describe('relative anchor requests', () => {
  it.each(['regionen', 'gebiete', 'wege', 'seilschaft'] as const)('builds single-item %s requests without a visible-row permutation', (entity) => {
    const items = new Map<string, PositionedItem>([['one', { entity, id: 1, parentId: 4 }], ['two', { entity, id: 2, parentId: 4 }]])
    expect(relativeReorderRequest({ keys: ['two'], target: { key: 'one', dropPosition: 'before' } }, items))
      .toEqual({ entity, payload: { id: 2, anchor_id: 1, placement: 'before', parent_id: 4 } })
  })

  it('distinguishes summit groups, climbing days, and nullable country scopes', () => {
    const items = new Map<string, PositionedItem>([
      ['a', { entity: 'gipfel', id: 1, parentId: 4, gruppeId: null }], ['b', { entity: 'gipfel', id: 2, parentId: 4, gruppeId: 5 }],
      ['c', { entity: 'begehungen', id: 3, datum: '2025-01-01' }], ['d', { entity: 'begehungen', id: 4, datum: '2025-01-02' }],
      ['e', { entity: 'regionen', id: 5, parentId: null }], ['f', { entity: 'regionen', id: 6, parentId: null }],
    ])
    const drop = (moved: string, anchor: string) => relativeReorderRequest({ keys: [moved], target: { key: anchor, dropPosition: 'after' } }, items)
    expect(drop('a', 'b')).toBeNull()
    items.set('b', { entity: 'gipfel', id: 2, parentId: 4, gruppeId: null })
    expect(drop('b', 'a')).toEqual({ entity: 'gipfel', payload: { id: 2, anchor_id: 1, placement: 'after', parent_id: 4, gruppe_id: null } })
    expect(drop('c', 'd')).toBeNull()
    expect(drop('a', 'c')).toBeNull()
    expect(drop('f', 'e')).toEqual({ entity: 'regionen', payload: { id: 6, anchor_id: 5, placement: 'after', parent_id: null } })
    items.set('d', { entity: 'begehungen', id: 4, datum: '2025-01-01' })
    expect(drop('d', 'c')).toEqual({ entity: 'begehungen', payload: { id: 4, anchor_id: 3, placement: 'after', datum: '2025-01-01' } })
  })

  it('rejects cross-parent, unknown, self, multi-item, and on-target drops', () => {
    const items = new Map<string, PositionedItem>([['a', { entity: 'wege', id: 1, parentId: 4 }], ['b', { entity: 'wege', id: 2, parentId: 5 }]])
    expect(relativeReorderRequest({ keys: ['a'], target: { key: 'b', dropPosition: 'before' } }, items)).toBeNull()
    expect(relativeReorderRequest({ keys: ['a'], target: { key: 'a', dropPosition: 'before' } }, items)).toBeNull()
    expect(relativeReorderRequest({ keys: ['a', 'b'], target: { key: 'b', dropPosition: 'before' } }, items)).toBeNull()
    expect(relativeReorderRequest({ keys: ['missing'], target: { key: 'a', dropPosition: 'before' } }, items)).toBeNull()
    expect(relativeReorderRequest({ keys: ['b'], target: { key: 'a', dropPosition: 'on' } }, items)).toBeNull()
  })
})

describe('draft ordering', () => {
  it('moves stable-key objects without mutating metadata or the source', () => {
    const items = [{ key: 'a', note: 'A' }, { key: 'b', note: 'B' }, { key: 'c', note: 'C' }]
    const moved = moveRelative(items, (item) => item.key, 'c', 'a', 'before')
    expect(moved?.map((item) => item.key)).toEqual(['c', 'a', 'b'])
    expect(moved?.[0]).toBe(items[2])
    expect(items.map((item) => item.key)).toEqual(['a', 'b', 'c'])
    expect(moveRelative(items, (item) => item.key, 'a', 'c', 'after')?.map((item) => item.key)).toEqual(['b', 'c', 'a'])
    expect(moveRelative(items, (item) => item.key, 'a', 'a', 'after')).toBeNull()
    expect(moveRelative(items, (item) => item.key, 'missing', 'a', 'before')).toBeNull()
  })
})
