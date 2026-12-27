import { describe, expect, it } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { detailPath, searchAfterMove } from './hierarchy-edit.ts'

describe('edited hierarchy navigation', () => {
  it('reconstructs raw paths from complete detail records', () => {
    expect(detailPath('land', fx.landDetail)).toMatchObject({ landId: 34, landName: 'Deutschland' })
    expect(detailPath('gruppe', fx.gruppeDetail)).toMatchObject({ landId: 34, regionId: 1, gebietId: 12, gruppeId: 40 })
    expect(detailPath('weg', fx.wegDetail)).toMatchObject({ landId: 34, regionId: 1, gebietId: 12, gipfelId: 88, wegId: 7 })
  })

  it('clears only known incompatible scopes, preserving descendants and unrelated filters', () => {
    const search = { land: 34, region: 1, gebiet: 12, gruppe: 40, gipfel: 88, q: 'keep', mine: 1 as const, grdmin: 5, page: 3, sel: 'gruppe:40' as const }
    const next = searchAfterMove(search, { landId: 33, regionId: 2, gebietId: 14, gruppeId: 40 })
    expect(next).toEqual({ ...search, land: undefined, region: undefined, gebiet: undefined })
    expect(next.gipfel).toBe(88)
    expect(searchAfterMove(search, { landId: 34, regionId: 1 })).toBe(search)
  })
})
