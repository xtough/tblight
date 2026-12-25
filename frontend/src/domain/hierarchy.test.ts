import { describe, expect, it } from 'vitest'
import { ancestorExpandedKeys, buildBreadcrumbSegments, searchForBreadcrumbClick } from './hierarchy.ts'

describe('buildBreadcrumbSegments', () => {
  it('returns only an active root segment when path is empty', () => {
    expect(buildBreadcrumbSegments('Alle', {})).toEqual([
      { level: 'root', label: 'Alle', active: true },
    ])
  })

  it('builds the full path including optional Gipfelgruppe when present', () => {
    expect(
      buildBreadcrumbSegments('Alle', {
        landId: 1,
        landName: 'Deutschland',
        regionId: 1,
        regionName: 'Sachsen',
        gebietId: 10,
        gebietName: 'Schrammsteine',
        gruppeId: 50,
        gruppeName: 'Schrammtor',
        gipfelId: 101,
        gipfelName: 'Schrammtorwächter',
        wegId: 1001,
        wegName: 'Alter Weg',
      }),
    ).toEqual([
      { level: 'root', label: 'Alle', active: false },
      { level: 'land', id: 1, key: 'land:1', label: 'Deutschland', active: false },
      { level: 'region', id: 1, key: 'region:1', label: 'Sachsen', active: false },
      { level: 'gebiet', id: 10, key: 'gebiet:10', label: 'Schrammsteine', active: false },
      { level: 'gruppe', id: 50, key: 'gruppe:50', label: 'Schrammtor', active: false },
      { level: 'gipfel', id: 101, key: 'gipfel:101', label: 'Schrammtorwächter', active: false },
      { level: 'weg', id: 1001, key: 'weg:1001', label: 'Alter Weg', active: true },
    ])
  })

  it('omits Gipfelgruppe when summit is ungrouped', () => {
    const segs = buildBreadcrumbSegments('All', {
      landId: 1,
      landName: 'Deutschland',
      regionId: 1,
      regionName: 'Sachsen',
      gebietId: 10,
      gebietName: 'Schrammsteine',
      gruppeId: null,
      gruppeName: null,
      gipfelId: 100,
      gipfelName: 'Falkenstein',
    })
    expect(segs.map((s) => s.level)).toEqual(['root', 'land', 'region', 'gebiet', 'gipfel'])
    expect(segs.at(-1)?.active).toBe(true)
  })
})

describe('ancestorExpandedKeys', () => {
  it('returns strictly ancestor branch keys for a selected Weg', () => {
    expect(
      ancestorExpandedKeys(
        { landId: 1, regionId: 2, gebietId: 10, gruppeId: 50, gipfelId: 101, wegId: 1001 },
        { level: 'weg', id: 1001 },
      ),
    ).toEqual(['land:1', 'region:2', 'gebiet:10', 'gruppe:50', 'gipfel:101'])
  })

  it('stops above the selected branch level so selecting a summit does not force-expand it', () => {
    expect(
      ancestorExpandedKeys(
        { landId: 1, regionId: 2, gebietId: 10, gipfelId: 100 },
        { level: 'gipfel', id: 100 },
      ),
    ).toEqual(['land:1', 'region:2', 'gebiet:10'])
  })

  it('expands all present filter branch keys when nothing is selected', () => {
    expect(ancestorExpandedKeys({ landId: 1, regionId: 2, gebietId: 10 })).toEqual([
      'land:1',
      'region:2',
      'gebiet:10',
    ])
  })
})

describe('searchForBreadcrumbClick', () => {
  const full = {
    land: 1,
    region: 2,
    gebiet: 10,
    gruppe: 50,
    gipfel: 101,
    grdmin: 5,
    q: 'Weg',
    mine: 1 as const,
    view: 'list' as const,
    page: 3,
    sel: 'weg:1001' as const,
  }

  it('clears geographic filters and selection on root click while preserving non-geo filters', () => {
    expect(searchForBreadcrumbClick(full, { level: 'root', label: 'Alle', active: false })).toEqual({
      land: undefined,
      region: undefined,
      gebiet: undefined,
      gruppe: undefined,
      gipfel: undefined,
      grdmin: 5,
      q: 'Weg',
      mine: 1,
      view: 'list',
      page: undefined,
      sel: undefined,
    })
  })

  it('selects clicked ancestor and clears strictly deeper geographic filters', () => {
    expect(
      searchForBreadcrumbClick(full, {
        level: 'gebiet',
        id: 10,
        key: 'gebiet:10',
        label: 'Schrammsteine',
        active: false,
      }),
    ).toEqual({
      land: 1,
      region: 2,
      gebiet: 10,
      gruppe: undefined,
      gipfel: undefined,
      grdmin: 5,
      q: 'Weg',
      mine: 1,
      view: 'list',
      page: undefined,
      sel: 'gebiet:10',
    })
  })
})
