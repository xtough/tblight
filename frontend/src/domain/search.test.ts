import { describe, expect, it } from 'vitest'
import {
  optInt,
  optPage,
  optText,
  optWegeView,
  parseBegehungenSearch,
  parseGebieteSearch,
  parseWegeSearch,
} from './search.ts'

describe('primitive parsers', () => {
  it('optInt accepts positive integers from numbers and strings', () => {
    expect(optInt(12)).toBe(12)
    expect(optInt('12')).toBe(12)
  })
  it.each([0, -1, 1.5, 'abc', '', ' ', null, undefined, {}, true])('optInt rejects %j', (value) => {
    expect(optInt(value)).toBeUndefined()
  })
  it('optInt honors a custom minimum', () => {
    expect(optInt(0, 0)).toBe(0)
  })
  it('optText trims and drops empty strings', () => {
    expect(optText('  Alter Weg ')).toBe('Alter Weg')
    expect(optText('   ')).toBeUndefined()
    expect(optText(42)).toBe('42')
    expect(optText(null)).toBeUndefined()
  })
  it('optPage omits the default page', () => {
    expect(optPage(1)).toBeUndefined()
    expect(optPage(3)).toBe(3)
    expect(optPage('x')).toBeUndefined()
  })
  it('optWegeView keeps list and omits tree/invalid values', () => {
    expect(optWegeView('list')).toBe('list')
    expect(optWegeView('tree')).toBeUndefined()
    expect(optWegeView('other')).toBeUndefined()
    expect(optWegeView(null)).toBeUndefined()
  })
})

describe('view search parsers', () => {
  it('parses wege search with hierarchy filters and view mode, dropping invalid values', () => {
    expect(
      parseWegeSearch({
        land: '34',
        region: 6,
        gebiet: '12',
        grdmin: 0,
        grdmax: 'x',
        q: ' Weg ',
        view: 'list',
        page: 3,
        weg: -4,
      }),
    ).toEqual({
      land: 34,
      region: 6,
      gebiet: 12,
      grdmin: 0,
      q: 'Weg',
      view: 'list',
      page: 3,
    })
  })
  it('omits default tree view mode and invalid hierarchy ids', () => {
    expect(parseWegeSearch({ land: 0, region: 'bad', view: 'tree' })).toEqual({})
  })
  it('returns an empty object for empty input', () => {
    expect(parseWegeSearch({})).toEqual({})
    expect(parseGebieteSearch({ region: 'nope' })).toEqual({})
  })
  it('parses begehungen search', () => {
    expect(parseBegehungenSearch({ person: 83, jahr: '2024', page: 1, beg: 5 })).toEqual({
      person: 83,
      jahr: 2024,
      beg: 5,
    })
  })
})
