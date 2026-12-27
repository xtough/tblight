import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import * as fx from '../test/fixtures.ts'
import { requestUrl } from '../test/render.tsx'
import { UpperHierarchyEditor, type UpperEditRequest } from './UpperHierarchyEditor.tsx'

afterEach(() => vi.unstubAllGlobals())

const requests: UpperEditRequest[] = [
  { entity: 'land', detail: { ...fx.landDetail, TYPISCH: 'T' } },
  { entity: 'region', detail: { ...fx.regionDetail, B: 'T' } },
  { entity: 'gebiet', detail: { ...fx.gebietDetail, B: 'T', Q: 0 } },
  { entity: 'gruppe', detail: { ...fx.gruppeDetail, B: 'T', QGR: 0, KINDFGR: 0 } },
]

function setup(request: UpperEditRequest, { fail = false, result = request.detail } = {}) {
  const saved = vi.fn<(path: HierarchyPathSource, moved: boolean) => void>()
  const cancel = vi.fn<() => void>()
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    if (input instanceof Request && input.method === 'PUT') return new Response(JSON.stringify(fail ? { detail: 'Invalid parent' } : result), { status: fail ? 422 : 200 })
    const path = requestUrl(input).pathname
    const data = path === '/api/laender' ? fx.laender : path === '/api/regionen' ? fx.regionen : path === '/api/gebiete'
      ? [...fx.gebiete, { ...fx.gebiete[0], ID: 14, GEBIET: 'Destination', REGION_ID: 2, LAND_ID: 33 }]
      : path === '/api/gesteine' ? [{ ID: 1, GESTEIN: 'Sandstone' }]
        : path === '/api/skalen' ? [{ ID: 1, SKALA: 'Saxon' }]
          : [{ ID: 0, Q: '~' }, { ID: 1, Q: '★' }]
    return new Response(JSON.stringify(data), { status: 200 })
  })
  vi.stubGlobal('fetch', fetchSpy)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><UpperHierarchyEditor request={request} onCancel={cancel} onSaved={saved} /></QueryClientProvider>)
  return { saved, cancel, fetchSpy }
}

describe('upper hierarchy editor', () => {
  it.each(requests)('prefills and saves $entity without resubmitting unchanged optional fields', async (request) => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup(request)
    expect(screen.getByRole('checkbox')).toBeChecked()
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Updated')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    const payload = await write.json() as Record<string, unknown>
    expect(Object.values(payload)).toContain('Updated')
    expect(payload).not.toHaveProperty('B')
    expect(payload).not.toHaveProperty('NOTIZ')
    expect(payload).not.toHaveProperty('Q')
    expect(payload).not.toHaveProperty('TYPISCH')
    expect(saved.mock.calls[0]?.[1]).toBe(false)
  })

  it('preserves zero quality and unresolved ratings until explicitly edited', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup({ entity: 'gebiet', detail: { ...fx.gebietDetail, Q: 99 } })
    expect(screen.getByRole('combobox', { name: 'Qualität' })).toHaveValue('99')
    await user.clear(screen.getByRole('textbox', { name: 'Notiz' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Changed')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await write.json()).toEqual({ GEBIET: 'Schrammsteine', REGION_ID: 1, NOTIZ: 'Changed' })
  })

  it('allows clearing a region country and alternate name explicitly', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup(requests[1]!, { result: { ...fx.regionDetail, LAND_ID: null, LAND: null } })
    await user.selectOptions(screen.getByRole('combobox', { name: 'Land' }), '')
    await user.clear(screen.getByRole('textbox', { name: 'Alternativname' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await write.json()).toEqual({ REGION: 'Sächsische Schweiz', LAND_ID: null, NAME2: null })
    expect(saved.mock.calls[0]?.[1]).toBe(true)
  })

  it('warns before moving an occupied group and reports new ancestors', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup(requests[3]!, { result: { ...fx.gruppeDetail, GEBIET_ID: 14, GEBIET: 'Destination', REGION_ID: 2, LAND_ID: 33 } })
    expect(screen.getByRole('combobox', { name: 'Kinderfreundlichkeit' })).toHaveValue('0')
    await screen.findByRole('option', { name: 'Destination' })
    await user.selectOptions(screen.getByRole('combobox', { name: 'Gebiet' }), '14')
    expect(screen.getByText(/ihre 1 Gipfel mit/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await write.json()).toEqual({ GRUPPE: 'Gruppe am Falkenstein', GEBIET_ID: 14 })
    expect(saved.mock.calls[0]).toEqual([expect.objectContaining({ landId: 33, regionId: 2, gebietId: 14, gruppeId: 40 }), true])
  })

  it('keeps failed drafts and cancellation does not retry writes', async () => {
    const user = userEvent.setup()
    const { cancel, saved, fetchSpy } = setup(requests[0]!, { fail: true })
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Draft')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid parent')
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(cancel).toHaveBeenCalledOnce()
    expect(saved).not.toHaveBeenCalled()
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(1)
  })
})
