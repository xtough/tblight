import { describe, expect, it } from 'vitest'
import type { Person } from '../api/types.ts'
import { filterAndSortPersonen, formatPersonListName, personMatchesQuery } from './personen.ts'

const sample: Person[] = [
  {
    ID: 1,
    NAME: 'Muster',
    VORNAME: 'Max',
    SPITZNAME: null,
    N_BEGEHUNGEN: 50,
    LAST_DATUM: '2026-09-19',
    IS_OWNER: true,
    IS_SEILPARTNER: false,
    IS_NUTZER: true,
  },
  {
    ID: 2,
    NAME: 'Berg',
    VORNAME: 'Erika',
    SPITZNAME: 'Riki',
    N_BEGEHUNGEN: 12,
    LAST_DATUM: '2025-07-01',
    IS_OWNER: false,
    IS_SEILPARTNER: true,
    IS_NUTZER: false,
  },
  {
    ID: 3,
    NAME: 'Adler',
    VORNAME: 'Tom',
    SPITZNAME: null,
    N_BEGEHUNGEN: 30,
    LAST_DATUM: '2024-05-10',
    IS_OWNER: false,
    IS_SEILPARTNER: true,
    IS_NUTZER: false,
  },
  {
    ID: 4,
    NAME: 'Zero',
    VORNAME: 'Anna',
    SPITZNAME: 'Anni',
    N_BEGEHUNGEN: 0,
    LAST_DATUM: null,
    IS_OWNER: false,
    IS_SEILPARTNER: false,
    IS_NUTZER: false,
  },
]

describe('personen domain helpers', () => {
  it('matches query against first name, last name, nickname and combined forms', () => {
    expect(personMatchesQuery(sample[1]!, 'riki')).toBe(true)
    expect(personMatchesQuery(sample[1]!, 'erika berg')).toBe(true)
    expect(personMatchesQuery(sample[1]!, 'Berg, Erika')).toBe(true)
    expect(personMatchesQuery(sample[1]!, 'missing')).toBe(false)
    expect(personMatchesQuery(sample[1]!, '   ')).toBe(true)
  })

  it('sorts alphabetically by default and includes zero-ascent persons', () => {
    const res = filterAndSortPersonen(sample)
    expect(res.map((p) => p.ID)).toEqual([3, 2, 1, 4])
  })

  it('filters to rope partners when partnersOnly is enabled', () => {
    const res = filterAndSortPersonen(sample, { partnersOnly: true })
    expect(res.map((p) => p.ID)).toEqual([3, 2])
  })

  it('sorts by shared ascent count descending', () => {
    const res = filterAndSortPersonen(sample, { sort: 'count' })
    expect(res.map((p) => p.ID)).toEqual([1, 3, 2, 4])
  })

  it('sorts by recency descending with null dates last', () => {
    const res = filterAndSortPersonen(sample, { sort: 'recent' })
    expect(res.map((p) => p.ID)).toEqual([1, 2, 3, 4])
  })

  it('formats list names cleanly for full, first-only, last-only, and empty names', () => {
    expect(formatPersonListName({ NAME: 'Berg', VORNAME: 'Erika' })).toBe('Berg, Erika')
    expect(formatPersonListName({ NAME: null, VORNAME: 'Dirk' })).toBe('Dirk')
    expect(formatPersonListName({ NAME: 'Schulz', VORNAME: null })).toBe('Schulz')
    expect(formatPersonListName({ NAME: null, VORNAME: null })).toBe('–')
  })
})
