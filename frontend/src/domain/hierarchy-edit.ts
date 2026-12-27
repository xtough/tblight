import type { GebietDetail, GipfelDetail, GruppeDetail, HierarchyEntity, LandDetail, RegionDetail, WegDetail } from '../api/types.ts'
import type { HierarchyPathSource } from './hierarchy.ts'
import type { WegeSearch } from './search.ts'

export function detailPath(entity: HierarchyEntity, record: LandDetail | RegionDetail | GebietDetail | GruppeDetail | GipfelDetail | WegDetail): HierarchyPathSource {
  return {
    landId: entity === 'land' ? record.ID : 'LAND_ID' in record ? record.LAND_ID : undefined,
    landName: 'LAND' in record ? record.LAND : undefined,
    regionId: entity === 'region' ? record.ID : 'REGION_ID' in record ? record.REGION_ID : undefined,
    regionName: 'REGION' in record ? record.REGION : undefined,
    gebietId: entity === 'gebiet' ? record.ID : 'GEBIET_ID' in record ? record.GEBIET_ID : undefined,
    gebietName: 'GEBIET' in record ? record.GEBIET : undefined,
    gruppeId: entity === 'gruppe' ? record.ID : 'GRUPPE_ID' in record ? record.GRUPPE_ID : undefined,
    gruppeName: 'GRUPPE' in record ? record.GRUPPE : undefined,
    gipfelId: entity === 'gipfel' ? record.ID : 'GIPFEL_ID' in record ? record.GIPFEL_ID : undefined,
    gipfelName: 'GIPFEL' in record ? record.GIPFEL : undefined,
    wegId: entity === 'weg' ? record.ID : undefined,
    wegName: 'WEG' in record ? record.WEG : undefined,
  }
}

export function searchAfterMove(search: WegeSearch, path: HierarchyPathSource): WegeSearch {
  const next = { ...search }
  let changed = false
  for (const [key, parent] of [['land', 'landId'], ['region', 'regionId'], ['gebiet', 'gebietId'], ['gruppe', 'gruppeId'], ['gipfel', 'gipfelId']] as const) {
    if (next[key] !== undefined && path[parent] !== undefined && next[key] !== path[parent]) {
      next[key] = undefined
      changed = true
    }
  }
  return changed ? next : search
}
