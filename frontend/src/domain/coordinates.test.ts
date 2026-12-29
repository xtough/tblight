import { describe, expect, it } from 'vitest'
import {
  formatWgs84,
  formatWgs84OrEmpty,
  isValidWgs84,
  parseCoordinates,
} from './coordinates.ts'

function parseValid(input: string) {
  const result = parseCoordinates(input)
  return result.status === 'valid' ? result : null
}

describe('parseCoordinates', () => {
  it('returns empty status for blank or whitespace strings', () => {
    expect(parseCoordinates('')).toEqual({ status: 'empty', lat: null, lon: null })
    expect(parseCoordinates('   \t\n ')).toEqual({ status: 'empty', lat: null, lon: null })
  })

  it('parses Decimal Degrees (DD) with dot/comma decimals, signs, and hemispheres', () => {
    const expected = { status: 'valid', lat: 50.91639, lon: 14.22167, format: 'DD' }
    expect(parseCoordinates('50.91639, 14.22167')).toEqual(expected)
    expect(parseCoordinates('50.91639,14.22167')).toEqual(expected)
    expect(parseCoordinates('50,91639; 14,22167')).toEqual(expected)
    expect(parseCoordinates('50,91639 / 14,22167')).toEqual(expected)
    expect(parseCoordinates('50,91639 14,22167')).toEqual(expected)
    expect(parseCoordinates('N 50.91639 E 14.22167')).toEqual(expected)
    expect(parseCoordinates('50.91639° N, 14.22167° O')).toEqual(expected)
    expect(parseCoordinates('50,91639° N, 14,22167° O')).toEqual(expected)

    expect(parseCoordinates('-33.8688, 151.2093')).toEqual({
      status: 'valid',
      lat: -33.8688,
      lon: 151.2093,
      format: 'DD',
    })
    expect(parseCoordinates('33.8688° S, 151.2093° W')).toEqual({
      status: 'valid',
      lat: -33.8688,
      lon: -151.2093,
      format: 'DD',
    })
  })

  it('parses Degrees Decimal Minutes (DDM) with dot/comma and German O', () => {
    const r1 = parseValid("50° 54.9834' N, 14° 13.3002' O")
    expect(r1?.format).toBe('DDM')
    expect(r1?.lat).toBeCloseTo(50.91639, 5)
    expect(r1?.lon).toBeCloseTo(14.22167, 5)

    const r2 = parseValid('N50 54,983 O14 13,300')
    expect(r2?.format).toBe('DDM')
    expect(r2?.lat).toBeCloseTo(50.9163833, 5)
    expect(r2?.lon).toBeCloseTo(14.2216667, 5)

    const r3 = parseValid('50° 54,983′ N, 14° 13,300′ O')
    expect(r3?.format).toBe('DDM')
    expect(r3?.lat).toBeCloseTo(50.9163833, 5)
    expect(r3?.lon).toBeCloseTo(14.2216667, 5)
  })

  it('parses Degrees Minutes Seconds (DMS) in all common guidebook notations', () => {
    for (const input of [
      '50° 54\' 59.0" N, 14° 13\' 18.0" E',
      '50°54\'59"N 14°13\'18"O',
      '50 54 59 N 14 13 18 E',
      '50° 54′ 59″ N 14° 13′ 18″ O',
    ]) {
      const r = parseValid(input)
      expect(r?.format).toBe('DMS')
      expect(r?.lat).toBeCloseTo(50.9163889, 5)
      expect(r?.lon).toBeCloseTo(14.2216667, 5)
    }
  })

  it('handles longitude-first order when explicit hemisphere letters are present', () => {
    const r = parseValid('14°13\'18"E 50°54\'59"N')
    expect(r?.format).toBe('DMS')
    expect(r?.lat).toBeCloseTo(50.9163889, 5)
    expect(r?.lon).toBeCloseTo(14.2216667, 5)
    expect(parseCoordinates('O 14.22167, N 50.91639')).toEqual({
      status: 'valid',
      lat: 50.91639,
      lon: 14.22167,
      format: 'DD',
    })
  })

  it('accepts valid zero and extreme boundary coordinates', () => {
    expect(parseCoordinates('0, 0')).toEqual({ status: 'valid', lat: 0, lon: 0, format: 'DD' })
    expect(parseCoordinates('-0, 0')).toEqual({ status: 'valid', lat: 0, lon: 0, format: 'DD' })
    expect(parseCoordinates('-90, -180')).toEqual({ status: 'valid', lat: -90, lon: -180, format: 'DD' })
    expect(parseCoordinates('90, 180')).toEqual({ status: 'valid', lat: 90, lon: 180, format: 'DD' })
  })

  it('rejects out-of-range latitudes, longitudes, minutes, and seconds', () => {
    expect(parseCoordinates('95.0, 14.0')).toEqual({ status: 'invalid', error: 'latitude_out_of_range' })
    expect(parseCoordinates('-90.1, 14.0')).toEqual({ status: 'invalid', error: 'latitude_out_of_range' })
    expect(parseCoordinates('50.0, 181.0')).toEqual({ status: 'invalid', error: 'longitude_out_of_range' })
    expect(parseCoordinates('50.0, -180.5')).toEqual({ status: 'invalid', error: 'longitude_out_of_range' })
    expect(parseCoordinates("50° 65' N, 14° 13' E")).toEqual({ status: 'invalid', error: 'minutes_out_of_range' })
    expect(parseCoordinates('50° 54\' 60" N, 14° 13\' 18" E')).toEqual({
      status: 'invalid',
      error: 'seconds_out_of_range',
    })
  })

  it('rejects contradictory sign + hemisphere, duplicate axis, ambiguous commas, and malformed text', () => {
    expect(parseCoordinates('-50° N, 14° E')).toEqual({ status: 'invalid', error: 'contradictory_sign' })
    expect(parseCoordinates('50° N, 14° S')).toEqual({ status: 'invalid', error: 'duplicate_axis' })
    expect(parseCoordinates('50,91639, 14,22167')).toEqual({ status: 'invalid', error: 'ambiguous_commas' })
    expect(parseCoordinates('50,91639')).toEqual({ status: 'invalid', error: 'invalid_format' })
    expect(parseCoordinates('not a coordinate')).toEqual({ status: 'invalid', error: 'invalid_format' })
    expect(parseCoordinates('50.91639')).toEqual({ status: 'invalid', error: 'invalid_format' })
  })
})

describe('WGS84 formatting helpers', () => {
  it('formats coordinates and preserves valid zero', () => {
    expect(formatWgs84(50.91639, 14.22167)).toBe('50.916390, 14.221670')
    expect(formatWgs84OrEmpty(0, 0)).toBe('0.000000, 0.000000')
    expect(formatWgs84OrEmpty(null, 14)).toBe('')
    expect(formatWgs84OrEmpty(undefined, undefined)).toBe('')
    expect(isValidWgs84(0, 0)).toBe(true)
    expect(isValidWgs84(91, 0)).toBe(false)
    expect(isValidWgs84(null, 0)).toBe(false)
  })
})
