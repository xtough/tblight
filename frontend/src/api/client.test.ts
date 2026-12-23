import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, buildUrl, getJson } from './client.ts'
import { fetchGipfelDetail, fetchWege } from './endpoints.ts'

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn<typeof fetch>(async () =>
    new Response(typeof body === 'string' ? body : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  )
  vi.stubGlobal('fetch', fn)
  return fn
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('buildUrl', () => {
  it('prefixes the API base and serializes params', () => {
    expect(buildUrl('/wege', { page: 2, gebiet_id: 12, search: 'Alter Weg' })).toBe(
      '/api/wege?page=2&gebiet_id=12&search=Alter+Weg',
    )
  })

  it('omits undefined, null and empty-string params', () => {
    expect(buildUrl('/wege', { page: 1, search: '', grdx_min: undefined, grdx_max: null })).toBe(
      '/api/wege?page=1',
    )
  })

  it('keeps zero values', () => {
    expect(buildUrl('/wege', { grdx_min: 0 })).toBe('/api/wege?grdx_min=0')
  })

  it('returns the bare path without params', () => {
    expect(buildUrl('/stats')).toBe('/api/stats')
  })
})

describe('getJson', () => {
  it('parses a JSON response shaped like the real API', async () => {
    const page = {
      total: 1,
      page: 1,
      page_size: 50,
      items: [{ ID: 7, WEG: 'Alter Weg', GIPFEL: 'Schrammtorwächter', N_BEGEHUNGEN: 3 }],
    }
    const fetchSpy = mockFetch(200, page)
    const result = await fetchWege({ page: 1, page_size: 50, gebiet_id: 12 })
    expect(result.items[0]?.WEG).toBe('Alter Weg')
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/wege?page=1&page_size=50&gebiet_id=12',
      expect.objectContaining({ headers: { Accept: 'application/json' } }),
    )
  })

  it('builds detail paths from the id', async () => {
    const fetchSpy = mockFetch(200, { ID: 88, GIPFEL: 'X', wege: [] })
    await fetchGipfelDetail(88)
    expect(fetchSpy.mock.calls[0]?.[0]).toBe('/api/gipfel/88')
  })

  it('throws ApiError with the FastAPI detail on 404', async () => {
    mockFetch(404, { detail: 'Not Found' })
    const error = await getJson('/nope').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(404)
    expect((error as ApiError).detail).toBe('Not Found')
  })

  it('throws ApiError with the raw body on a non-JSON 500', async () => {
    mockFetch(500, 'Internal Server Error')
    const error = await getJson('/stats').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(500)
    expect((error as ApiError).detail).toBe('Internal Server Error')
  })
})
