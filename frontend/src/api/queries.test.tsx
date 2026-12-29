import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  useCreateNutzer,
  useCreatePerson,
  useCreateBegehung,
  useDeleteBegehung,
  useDeleteHierarchy,
  useDeletePerson,
  useDeleteWegMslDuplicate,
  useEditLookup,
  useGebietDetail,
  useGipfelMap,
  useGradeUiaa,
  useGruppeDetail,
  useGruppen,
  useLandDetail,
  useOwner,
  usePersonDetail,
  useRegionDetail,
  useReorderEntity,
  useSaveHierarchy,
  useUpdateBegehung,
  useUpdatePerson,
  useWege,
} from './queries.ts'
import type { EditLookupName, HierarchySaveRequest, ReorderRequest } from './types.ts'

const saves: HierarchySaveRequest[] = [
  { entity: 'land', payload: { LAND: 'Country', NKZ: 'C' } },
  { entity: 'region', payload: { REGION: 'Region', LAND_ID: 1 } },
  { entity: 'gebiet', payload: { GEBIET: 'Area', REGION_ID: 1, Q: 0 } },
  { entity: 'gruppe', payload: { GRUPPE: 'Group', GEBIET_ID: 1, KINDFGR: 0 } },
  { entity: 'gipfel', payload: { GIPFEL: 'Summit', GEBIET_ID: 1, GRUPPE_ID: null } },
  { entity: 'weg', payload: { WEG: 'Route', GIPFEL_ID: 1, SI: 0, charakter: [] } },
]
const resourcePaths = { land: 'laender', region: 'regionen', gebiet: 'gebiete', gruppe: 'gipfelgruppen', gipfel: 'gipfel', weg: 'wege' }
const reorders: ReorderRequest[] = [
  { entity: 'regionen', payload: { id: 2, anchor_id: 1, placement: 'before', parent_id: null } },
  { entity: 'gebiete', payload: { id: 2, anchor_id: 1, placement: 'after', parent_id: 4 } },
  { entity: 'gipfel', payload: { id: 2, anchor_id: 1, placement: 'before', parent_id: 4, gruppe_id: null } },
  { entity: 'wege', payload: { id: 2, anchor_id: 1, placement: 'after', parent_id: 4 } },
  { entity: 'begehungen', payload: { id: 2, anchor_id: 1, placement: 'before', datum: '2025-01-01' } },
  { entity: 'seilschaft', payload: { id: 2, anchor_id: 1, placement: 'after', parent_id: 4 } },
]

function setup() {
  const fetchSpy = vi.fn<typeof fetch>(async () =>
    new Response(JSON.stringify({ total: 0, page: 1, page_size: 50, items: [] }), { status: 200 }),
  )
  vi.stubGlobal('fetch', fetchSpy)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { client, fetchSpy, wrapper }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('query hooks', () => {
  it.each(saves)('creates and updates typed hierarchy resource $entity', async (request) => {
    const { client, fetchSpy, wrapper } = setup()
    fetchSpy.mockImplementation(async () => new Response(JSON.stringify({ ID: 4 }), { status: 200 }))
    const invalidation = vi.spyOn(client, 'invalidateQueries')
    const hook = renderHook(() => useSaveHierarchy(), { wrapper })
    await hook.result.current.mutateAsync(request)
    await hook.result.current.mutateAsync({ ...request, id: 4 })
    const requests = fetchSpy.mock.calls.map(([input]) => input as Request)
    expect(requests.map((r) => [r.method, new URL(r.url).pathname])).toEqual([
      ['POST', `/api/${resourcePaths[request.entity]}`], ['PUT', `/api/${resourcePaths[request.entity]}/4`],
    ])
    expect(await requests[0]!.json()).toEqual(request.payload)
    expect(await requests[1]!.json()).toEqual(request.payload)
    const keys = invalidation.mock.calls.map(([arg]) => (arg as { queryKey: string[] }).queryKey[0])
    for (const key of ['laender', 'regionen', 'gebiete', 'gipfelgruppen', 'gipfel', 'wege', 'begehungen', 'personen', 'owner', 'stats', 'backup']) expect(keys).toContain(key)
  })

  it.each(saves)('deletes typed hierarchy resource $entity with explicit force', async ({ entity }) => {
    const { fetchSpy, wrapper } = setup()
    const hook = renderHook(() => useDeleteHierarchy(), { wrapper })
    await hook.result.current.mutateAsync({ entity, id: 4, force: true })
    const request = fetchSpy.mock.calls[0]![0] as Request
    expect(request.method).toBe('DELETE')
    expect(new URL(request.url).pathname).toBe(`/api/${resourcePaths[entity]}/4`)
    expect(new URL(request.url).searchParams.get('force')).toBe('true')
  })

  it.each(reorders)('sends only typed relative-anchor scope for $entity', async (input) => {
    const { client, fetchSpy, wrapper } = setup()
    const invalidation = vi.spyOn(client, 'invalidateQueries')
    const hook = renderHook(() => useReorderEntity(), { wrapper })
    await hook.result.current.mutateAsync(input)
    const request = fetchSpy.mock.calls[0]![0] as Request
    expect(new URL(request.url).pathname).toBe(`/api/${input.entity}/reorder`)
    expect(await request.json()).toEqual(input.payload)
    expect(invalidation).toHaveBeenCalledWith({ queryKey: ['begehungen'] })
    expect(invalidation).toHaveBeenCalledWith({ queryKey: ['gipfel'] })
  })

  it('uses ascent write/delete paths and refreshes related views', async () => {
    const { client, fetchSpy, wrapper } = setup()
    fetchSpy.mockImplementation(async () => new Response(JSON.stringify({ ID: 4 }), { status: 200 }))
    const invalidation = vi.spyOn(client, 'invalidateQueries')
    const create = renderHook(() => useCreateBegehung(), { wrapper })
    const update = renderHook(() => useUpdateBegehung(), { wrapper })
    const remove = renderHook(() => useDeleteBegehung(), { wrapper })
    const payload = { WEG_ID: 1, DATUM: '2025-01-01', GEZ: 0, seilschaft: [] }
    await create.result.current.mutateAsync(payload)
    await update.result.current.mutateAsync({ id: 4, payload })
    await remove.result.current.mutateAsync({ id: 4 })
    const requests = fetchSpy.mock.calls.map(([input]) => input as Request)
    expect(requests.map((r) => [r.method, new URL(r.url).pathname])).toEqual([
      ['POST', '/api/begehungen'], ['PUT', '/api/begehungen/4'], ['DELETE', '/api/begehungen/4'],
    ])
    expect(await requests[0]!.json()).toEqual(payload)
    expect(await requests[1]!.json()).toEqual(payload)
    expect(new URL(requests[2]!.url).search).toBe('')
    expect(invalidation).toHaveBeenCalledWith({ queryKey: ['personen'] })
    expect(invalidation).toHaveBeenCalledWith({ queryKey: ['stats'] })
  })

  it('does not invalidate or automatically force a failed deletion', async () => {
    const { client, fetchSpy, wrapper } = setup()
    fetchSpy.mockResolvedValue(new Response(JSON.stringify({ detail: { dependents: { WEGE: 2 }, blocked: true } }), { status: 409 }))
    const invalidation = vi.spyOn(client, 'invalidateQueries')
    const hook = renderHook(() => useDeleteHierarchy(), { wrapper })
    await expect(hook.result.current.mutateAsync({ entity: 'gipfel', id: 4 })).rejects.toMatchObject({ status: 409 })
    expect(fetchSpy).toHaveBeenCalledTimes(1)
    expect(invalidation).not.toHaveBeenCalled()
  })

  it.each<EditLookupName>([
    'gesteine', 'skalen', 'q', 'si', 'grdsprung', 'ausrichtung', 'status',
    'wertungheini', 'wertungkkf', 'a', 'c', 'e', 'info', 'lage', 'n', 's',
  ])('fetches the typed %s lookup without explorer filters', async (name) => {
    const { client, fetchSpy, wrapper } = setup()
    fetchSpy.mockResolvedValue(new Response(JSON.stringify([{ ID: 0 }]), { status: 200 }))
    const { result } = renderHook(() => useEditLookup(name), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    const request = fetchSpy.mock.calls[0]![0] as Request
    const url = new URL(request.url)
    expect(url.pathname).toBe(`/api/${name}`)
    expect(url.search).toBe('')
    expect(result.current.data?.[0]?.ID).toBe(0)
    expect(client.getQueryState(['edit-lookups', name])?.status).toBe('success')
  })

  it('scopes unfiltered group choices only to their area', async () => {
    const { fetchSpy, wrapper } = setup()
    const { result } = renderHook(() => useGruppen(12), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    const url = new URL((fetchSpy.mock.calls[0]![0] as Request).url)
    expect(url.pathname).toBe('/api/gipfelgruppen')
    expect([...url.searchParams.entries()]).toEqual([['gebiet_id', '12']])
  })

  it('reuses cached data for equal params', async () => {
    const { fetchSpy, wrapper } = setup()
    const first = renderHook(() => useWege({ page: 1, gebiet_id: 3 }), { wrapper })
    await waitFor(() => expect(first.result.current.isSuccess).toBe(true))
    const second = renderHook(() => useWege({ gebiet_id: 3, page: 1 }), { wrapper })
    await waitFor(() => expect(second.result.current.isSuccess).toBe(true))
    expect(fetchSpy).toHaveBeenCalledTimes(1)
  })

  it('requests again for different params', async () => {
    const { fetchSpy, wrapper } = setup()
    const { result, rerender } = renderHook(({ page }) => useWege({ page }), {
      wrapper,
      initialProps: { page: 1 },
    })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    rerender({ page: 2 })
    await waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(2))
  })

  it('fetches owner and hierarchy detail endpoints by resource path', async () => {
    const { fetchSpy, wrapper } = setup()
    renderHook(() => useOwner(), { wrapper })
    renderHook(() => useLandDetail(34), { wrapper })
    renderHook(() => useRegionDetail(1), { wrapper })
    renderHook(() => useGebietDetail(12), { wrapper })
    renderHook(() => useGruppeDetail(40), { wrapper })
    await waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(5))
    const urls = fetchSpy.mock.calls.map(([input]) => {
      const raw = input instanceof Request ? input.url : String(input)
      return new URL(raw, 'http://localhost').pathname
    })
    expect(urls).toEqual([
      '/api/owner',
      '/api/laender/34',
      '/api/regionen/1',
      '/api/gebiete/12',
      '/api/gipfelgruppen/40',
    ])
  })

  it('fetches person detail and invalidates related caches on person mutations', async () => {
    const { client, fetchSpy, wrapper } = setup()
    const invSpy = vi.spyOn(client, 'invalidateQueries')

    renderHook(() => usePersonDetail(5), { wrapper })
    await waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(1))
    const firstReq = fetchSpy.mock.calls[0]?.[0]
    expect(new URL(firstReq instanceof Request ? firstReq.url : String(firstReq), 'http://localhost').pathname).toBe(
      '/api/personen/5',
    )

    const createHook = renderHook(() => useCreatePerson(), { wrapper })
    await createHook.result.current.mutateAsync({ VORNAME: 'Lena', NAME: 'Weber' })

    const updateHook = renderHook(() => useUpdatePerson(), { wrapper })
    await updateHook.result.current.mutateAsync({ id: 5, payload: { VORNAME: 'Erika', NAME: 'Berg' } })

    const deleteHook = renderHook(() => useDeletePerson(), { wrapper })
    await deleteHook.result.current.mutateAsync({ id: 5, force: true })

    const deleteCall = fetchSpy.mock.calls.find(([input]) => input instanceof Request && input.method === 'DELETE')
    expect(deleteCall).toBeDefined()
    const deleteUrl = new URL((deleteCall![0] as Request).url, 'http://localhost')
    expect(deleteUrl.pathname).toBe('/api/personen/5')
    expect(deleteUrl.searchParams.get('force')).toBe('true')

    const invalidatedKeys = invSpy.mock.calls.map(([arg]) => JSON.stringify((arg as { queryKey?: unknown })?.queryKey))
    expect(invalidatedKeys).toContain(JSON.stringify(['personen']))
    expect(invalidatedKeys).toContain(JSON.stringify(['owner']))
    expect(invalidatedKeys).toContain(JSON.stringify(['begehungen']))
    expect(invalidatedKeys).toContain(JSON.stringify(['stats']))
  })

  it('creates initial Nutzer via POST /api/nutzer and invalidates all logbook queries', async () => {
    const { client, fetchSpy, wrapper } = setup()
    const invSpy = vi.spyOn(client, 'invalidateQueries')
    fetchSpy.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ ID: 1, PERSON: 5, NAME: 'Lovelace', VORNAME: 'Ada', SPITZNAME: 'Ada', IS_OWNER: true }),
        { status: 201 },
      ),
    )

    const hook = renderHook(() => useCreateNutzer(), { wrapper })
    const created = await hook.result.current.mutateAsync({ PERSON: 5 })
    expect(created).toEqual({
      ID: 1,
      PERSON: 5,
      NAME: 'Lovelace',
      VORNAME: 'Ada',
      SPITZNAME: 'Ada',
      IS_OWNER: true,
    })

    const req = fetchSpy.mock.calls[0]![0] as Request
    expect(req.method).toBe('POST')
    expect(new URL(req.url, 'http://localhost').pathname).toBe('/api/nutzer')
    expect(await req.json()).toEqual({ PERSON: 5 })

    const keys = invSpy.mock.calls.map(([arg]) => (arg as { queryKey?: string[] })?.queryKey?.[0])
    for (const key of ['laender', 'regionen', 'gebiete', 'gipfelgruppen', 'gipfel', 'wege', 'begehungen', 'personen', 'owner', 'stats', 'backup']) {
      expect(keys).toContain(key)
    }
  })

  it('fetches typed UIAA grades and deletes selected MSL duplicate with invalidation and error semantics', async () => {
    const { client, fetchSpy, wrapper } = setup()
    fetchSpy.mockResolvedValueOnce(
      new Response(JSON.stringify([{ GRDXUIAA: 14, GRDUIAA: 'VI+' }, { GRDXUIAA: 15, GRDUIAA: 'VII-' }]), { status: 200 }),
    )
    const uiaa = renderHook(() => useGradeUiaa(), { wrapper })
    await waitFor(() => expect(uiaa.result.current.isSuccess).toBe(true))
    expect(new URL((fetchSpy.mock.calls[0]![0] as Request).url).pathname).toBe('/api/gradeuiaa')
    expect(uiaa.result.current.data).toEqual([{ GRDXUIAA: 14, GRDUIAA: 'VI+' }, { GRDXUIAA: 15, GRDUIAA: 'VII-' }])

    const invSpy = vi.spyOn(client, 'invalidateQueries')
    fetchSpy.mockResolvedValueOnce(new Response(JSON.stringify({ deleted: { MSL: 1 } }), { status: 200 }))
    const delHook = renderHook(() => useDeleteWegMslDuplicate(), { wrapper })
    await delHook.result.current.mutateAsync({ wegId: 12, mslId: 302 })
    const delReq = fetchSpy.mock.calls[1]![0] as Request
    expect(delReq.method).toBe('DELETE')
    expect(new URL(delReq.url).pathname).toBe('/api/wege/12/msl/302')
    expect(new URL(delReq.url).search).toBe('')
    expect(invSpy).toHaveBeenCalledWith({ queryKey: ['wege'] })
    expect(invSpy).toHaveBeenCalledWith({ queryKey: ['begehungen'] })

    invSpy.mockClear()
    fetchSpy.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'No duplicate conflict remains' }), { status: 409 }),
    )
    await expect(delHook.result.current.mutateAsync({ wegId: 12, mslId: 301 })).rejects.toMatchObject({
      status: 409,
      detail: 'No duplicate conflict remains',
    })
    expect(invSpy).not.toHaveBeenCalled()

    // Verify nested MSL route save payload typing (partial, nullable subfield, explicit null)
    const saveHook = renderHook(() => useSaveHierarchy(), { wrapper })
    fetchSpy.mockImplementation(async () => new Response(JSON.stringify({ ID: 12 }), { status: 200 }))
    await saveHook.result.current.mutateAsync({
      entity: 'weg',
      id: 12,
      payload: { WEG: 'Memory', GIPFEL_ID: 1, msl: { NSL: 4, GRDAUIAA: 0, TZ: null } },
    })
    await saveHook.result.current.mutateAsync({
      entity: 'weg',
      id: 12,
      payload: { WEG: 'Memory', GIPFEL_ID: 1, msl: null },
    })
    expect(await (fetchSpy.mock.calls[3]![0] as Request).json()).toEqual({
      WEG: 'Memory', GIPFEL_ID: 1, msl: { NSL: 4, GRDAUIAA: 0, TZ: null },
    })
    expect(await (fetchSpy.mock.calls[4]![0] as Request).json()).toEqual({
      WEG: 'Memory', GIPFEL_ID: 1, msl: null,
    })
  })

  it('fetches typed summit map data with query filters and respects enabled flag', async () => {
    const { fetchSpy, wrapper } = setup()
    fetchSpy.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          total: 2,
          positioned: 1,
          unpositioned: 1,
          items: [
            {
              ID: 100,
              GIPFEL: 'Falkenstein',
              GPS_B: 50.91639,
              GPS_L: 14.22167,
              GEBIET_ID: 10,
              GEBIET: 'Elbsandstein',
              N_WEGE: 4,
              N_BEGEHUNGEN: 2,
              STATUS: 'led',
            },
          ],
          unpositioned_items: [
            { ID: 204, GIPFEL: 'Nebelturm', GEBIET_ID: 10, GEBIET: 'Elbsandstein', STATUS: 'unclimbed' },
          ],
        }),
        { status: 200 },
      ),
    )

    const disabled = renderHook(() => useGipfelMap({ gebiet_id: 10 }, false), { wrapper })
    expect(fetchSpy).not.toHaveBeenCalled()
    expect(disabled.result.current.data).toBeUndefined()

    const { result } = renderHook(
      () => useGipfelMap({ gebiet_id: 10, grdmin: 5, only_mine: true, search: 'Falk' }),
      { wrapper },
    )
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    const url = new URL((fetchSpy.mock.calls[0]![0] as Request).url)
    expect(url.pathname).toBe('/api/gipfel/map')
    expect(url.searchParams.get('gebiet_id')).toBe('10')
    expect(url.searchParams.get('grdmin')).toBe('5')
    expect(url.searchParams.get('only_mine')).toBe('true')
    expect(url.searchParams.get('search')).toBe('Falk')
    expect(result.current.data?.positioned).toBe(1)
    expect(result.current.data?.items[0]?.STATUS).toBe('led')
  })
})
