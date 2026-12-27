import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, buildUrl, cleanQuery, getBlob, postBinaryJson } from './client.ts'
import { fetchGipfelDetail, fetchStats, fetchWege } from './endpoints.ts'

function mockFetch(status: number, body: unknown, headers: Record<string, string> = {}) {
  const fn = vi.fn<typeof fetch>(async () =>
    new Response(typeof body === 'string' ? body : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json', ...headers },
    }),
  )
  vi.stubGlobal('fetch', fn)
  return fn
}

function capturedRequest(fetchSpy: ReturnType<typeof mockFetch>, index = 0): Request {
  const input = fetchSpy.mock.calls[index]?.[0]
  expect(input).toBeInstanceOf(Request)
  return input as Request
}

function relativeUrl(request: Request): string {
  const url = new URL(request.url, 'http://localhost')
  return `${url.pathname}${url.search}`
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

describe('cleanQuery', () => {
  it('drops undefined, null, and empty string while keeping 0 and false', () => {
    expect(
      cleanQuery({
        page: 1,
        grdx_min: 0,
        only_mine: false,
        search: '',
        gebiet_id: null,
        region_id: undefined,
      }),
    ).toEqual({ page: 1, grdx_min: 0, only_mine: false })
  })
})

describe('typed API client', () => {
  it('parses a JSON response and omits empty/null/undefined query params', async () => {
    const page = {
      total: 1,
      page: 1,
      page_size: 50,
      items: [{ ID: 7, WEG: 'Alter Weg', GIPFEL: 'Schrammtorwächter', N_BEGEHUNGEN: 3 }],
    }
    const fetchSpy = mockFetch(200, page)
    const result = await fetchWege({
      page: 1,
      page_size: 50,
      gebiet_id: 12,
      search: '',
      grdx_min: null,
      grdx_max: undefined,
    })
    expect(result.items[0]?.WEG).toBe('Alter Weg')
    const req = capturedRequest(fetchSpy)
    expect(relativeUrl(req)).toBe('/api/wege?page=1&page_size=50&gebiet_id=12')
    expect(req.headers.get('Accept')).toBe('application/json')
  })

  it('builds detail paths from path parameters', async () => {
    const fetchSpy = mockFetch(200, { ID: 88, GIPFEL: 'X', wege: [] })
    await fetchGipfelDetail(88)
    expect(relativeUrl(capturedRequest(fetchSpy))).toBe('/api/gipfel/88')
  })

  it('throws ApiError with the FastAPI detail on 404', async () => {
    mockFetch(404, { detail: 'Not Found' })
    const error = await fetchGipfelDetail(999).catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(404)
    expect((error as ApiError).detail).toBe('Not Found')
  })

  it('throws ApiError with the raw body on a non-JSON 500', async () => {
    mockFetch(500, 'Internal Server Error', { 'Content-Type': 'text/plain' })
    const error = await fetchStats().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(500)
    expect((error as ApiError).detail).toBe('Internal Server Error')
  })

  it('throws ApiError with fallback object on empty error body', async () => {
    mockFetch(503, '', { 'Content-Type': 'text/plain' })
    const error = await fetchStats().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(503)
    expect((error as ApiError).detail).toEqual({})
  })
})

describe('binary backup helpers', () => {
  it('downloads a blob and parses the Content-Disposition filename', async () => {
    const fn = vi.fn<typeof fetch>(async () =>
      new Response('SQLite format 3', {
        status: 200,
        headers: {
          'Content-Type': 'application/zip',
          'Content-Disposition': 'attachment; filename="TB6_backup.sqlite.zip"',
        },
      }),
    )
    vi.stubGlobal('fetch', fn)
    const result = await getBlob('/backup', { format: 'zip' })
    expect(result.filename).toBe('TB6_backup.sqlite.zip')
    expect(await result.blob.text()).toBe('SQLite format 3')
    expect(fn).toHaveBeenCalledWith('/api/backup?format=zip', { signal: undefined })
  })

  it('posts binary bytes and parses JSON response or throws ApiError', async () => {
    const payload = { restored: true, input_format: 'zip' }
    const fetchSpy = mockFetch(200, payload)
    const blob = new Blob(['zip-bytes'], { type: 'application/zip' })
    const res = await postBinaryJson<typeof payload>('/backup/restore', blob, 'application/zip')
    expect(res).toEqual(payload)
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/backup/restore',
      expect.objectContaining({
        method: 'POST',
        headers: { Accept: 'application/json', 'Content-Type': 'application/zip' },
      }),
    )

    mockFetch(422, { detail: 'Corrupt archive' })
    const err = await postBinaryJson('/backup/restore', blob).catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(422)
    expect((err as ApiError).detail).toBe('Corrupt archive')
  })
})
