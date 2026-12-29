import { describe, expect, it } from 'vitest'
import {
  formatNodeKey,
  optFlag,
  optInt,
  optNodeKey,
  optPage,
  optPersonenSort,
  optText,
  optWegeView,
  parseBegehungenSearch,
  parseGebieteSearch,
  parseNodeKey,
  parsePersonenSearch,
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
  it('optWegeView keeps list and map and omits tree/invalid values', () => {
    expect(optWegeView('list')).toBe('list')
    expect(optWegeView('map')).toBe('map')
    expect(optWegeView('tree')).toBeUndefined()
    expect(optWegeView('other')).toBeUndefined()
    expect(optWegeView(null)).toBeUndefined()
  })
  it('optFlag accepts truthy 1/true values and rejects others', () => {
    expect(optFlag(1)).toBe(1)
    expect(optFlag('1')).toBe(1)
    expect(optFlag(true)).toBe(1)
    expect(optFlag('true')).toBe(1)
    expect(optFlag(0)).toBeUndefined()
    expect(optFlag('0')).toBeUndefined()
    expect(optFlag(false)).toBeUndefined()
    expect(optFlag('nope')).toBeUndefined()
  })
  it('parseNodeKey & optNodeKey validate typed hierarchy keys', () => {
    expect(parseNodeKey('gipfel:88')).toEqual({ level: 'gipfel', id: 88 })
    expect(optNodeKey('weg:12')).toBe('weg:12')
    expect(formatNodeKey('gruppe', 50)).toBe('gruppe:50')
    expect(parseNodeKey('bogus:12')).toBeUndefined()
    expect(parseNodeKey('weg:0')).toBeUndefined()
    expect(parseNodeKey('weg:-1')).toBeUndefined()
    expect(parseNodeKey('weg')).toBeUndefined()
    expect(parseNodeKey(123)).toBeUndefined()
  })
})

describe('view search parsers', () => {
  it('parses wege search with hierarchy filters, mine, sel and view mode, dropping invalid values', () => {
    expect(
      parseWegeSearch({
        land: '34',
        region: 6,
        gebiet: '12',
        gruppe: '50',
        gipfel: 101,
        grdmin: 0,
        grdmax: 'x',
        q: ' Weg ',
        mine: '1',
        view: 'list',
        page: 3,
        sel: 'gipfel:101',
        weg: -4,
      }),
    ).toEqual({
      land: 34,
      region: 6,
      gebiet: 12,
      gruppe: 50,
      gipfel: 101,
      grdmin: 0,
      q: 'Weg',
      mine: 1,
      view: 'list',
      page: 3,
      sel: 'gipfel:101',
    })
  })
  it('normalizes legacy ?weg=<id> into sel when sel is absent', () => {
    expect(parseWegeSearch({ weg: '123' })).toEqual({ sel: 'weg:123' })
    expect(parseWegeSearch({ sel: 'gebiet:10', weg: '123' })).toEqual({ sel: 'gebiet:10' })
  })
  it('omits default tree view mode and invalid hierarchy ids', () => {
    expect(parseWegeSearch({ land: 0, region: 'bad', view: 'tree' })).toEqual({})
    expect(parseWegeSearch({ view: 'map', gebiet: '10', sel: 'gipfel:100' })).toEqual({
      view: 'map',
      gebiet: 10,
      sel: 'gipfel:100',
    })
  })
  it('returns an empty object for empty input', () => {
    expect(parseWegeSearch({})).toEqual({})
    expect(parseGebieteSearch({ region: 'nope' })).toEqual({})
  })
  it('parses begehungen search including all and view mode', () => {
    expect(parseBegehungenSearch({ person: 83, jahr: '2024', all: '1', view: 'list', page: 1, beg: 5 })).toEqual({
      person: 83,
      jahr: 2024,
      all: 1,
      view: 'list',
      beg: 5,
    })
    expect(parseBegehungenSearch({ all: '0', view: 'tree' })).toEqual({})
    expect(parseBegehungenSearch({ view: 'map' })).toEqual({})
  })
  it('parses personen search with q, partners, sort, person and beg', () => {
    expect(optPersonenSort('count')).toBe('count')
    expect(optPersonenSort('recent')).toBe('recent')
    expect(optPersonenSort('name')).toBeUndefined()
    expect(optPersonenSort('bad')).toBeUndefined()

    expect(
      parsePersonenSearch({ q: ' Riki ', partners: '1', sort: 'recent', person: '5', beg: 501 }),
    ).toEqual({
      q: 'Riki',
      partners: 1,
      sort: 'recent',
      person: 5,
      beg: 501,
    })
    expect(parsePersonenSearch({ partners: '0', sort: 'name', person: 0, beg: -1 })).toEqual({})
  })
})
