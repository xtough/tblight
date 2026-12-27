import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HierarchyCreatePanel, type CreationContext } from './HierarchyCreatePanel.tsx'

afterEach(() => vi.unstubAllGlobals())

const cases: { context: CreationContext; path: string; payload: object }[] = [
  { context: { entity: 'land' }, path: 'laender', payload: { LAND: 'New', NKZ: 'NL' } },
  { context: { entity: 'region', parentId: 34, parentName: 'Country' }, path: 'regionen', payload: { REGION: 'New', LAND_ID: 34 } },
  { context: { entity: 'gebiet', parentId: 1, parentName: 'Region' }, path: 'gebiete', payload: { GEBIET: 'New', REGION_ID: 1 } },
  { context: { entity: 'gruppe', parentId: 12, parentName: 'Area' }, path: 'gipfelgruppen', payload: { GRUPPE: 'New', GEBIET_ID: 12 } },
  { context: { entity: 'gipfel', parentId: 12, parentName: 'Area' }, path: 'gipfel', payload: { GIPFEL: 'New', GEBIET_ID: 12, GRUPPE_ID: null } },
  { context: { entity: 'gipfel', parentId: 12, parentName: 'Area', gruppeId: 40 }, path: 'gipfel', payload: { GIPFEL: 'New', GEBIET_ID: 12, GRUPPE_ID: 40 } },
  { context: { entity: 'weg', parentId: 88, parentName: 'Summit' }, path: 'wege', payload: { WEG: 'New', GIPFEL_ID: 88 } },
]

function setup(context: CreationContext, { excluded = false, writeFailure = false, refreshFailure = false } = {}) {
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    if (request.method === 'POST') return new Response(JSON.stringify(writeFailure ? { detail: 'Invalid parent' } : { ID: 501 }), { status: writeFailure ? 422 : 201 })
    if (refreshFailure) return new Response(JSON.stringify({ detail: 'Refresh failed' }), { status: 503 })
    const level = new URL(request.url).searchParams.get('level')
    const items = excluded ? [] : [{ ID: 501, LAND: 'New', REGION: 'New', GEBIET: 'New', GRUPPE: 'New', GIPFEL: 'New', WEG: 'New', N_WEGE: 0 }]
    return new Response(JSON.stringify(level === 'gebiet_children'
      ? { level, gruppen: context.entity === 'gruppe' ? items : [], gipfel: context.entity === 'gipfel' ? items : [] }
      : { level, items }), { status: 200 })
  })
  vi.stubGlobal('fetch', fetchSpy)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const cancel = vi.fn<() => void>()
  const created = vi.fn<(id: number, excluded: boolean) => void>()
  render(<QueryClientProvider client={client}><HierarchyCreatePanel context={context} filters={{ only_mine: excluded || undefined }} onCancel={cancel} onCreated={created} /></QueryClientProvider>)
  return { fetchSpy, created, cancel }
}

describe('geographic creation form', () => {
  it.each(cases)('creates $context.entity with exact known parent payload', async ({ context, path, payload }) => {
    const user = userEvent.setup()
    const { fetchSpy, created } = setup(context)
    await user.type(screen.getByRole('textbox', { name: 'Name' }), ' New ')
    if (context.entity === 'land') await user.type(screen.getByRole('textbox', { name: 'Länderkennzeichen' }), 'NL')
    expect(screen.queryByRole('textbox', { name: /^Übergeordnet/ })?.getAttribute('value')).toBe(context.entity === 'land' ? undefined : String(context.parentId))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(created).toHaveBeenCalledWith(501, false))
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'POST')![0] as Request
    expect(new URL(request.url).pathname).toBe(`/api/${path}`)
    expect(await request.json()).toEqual(payload)
  })

  it('reports filtered-out creation without dropping the selected record', async () => {
    const user = userEvent.setup()
    const { created } = setup(cases[6]!.context, { excluded: true })
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'New')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(created).toHaveBeenCalledWith(501, true))
  })

  it('keeps a failed draft and cancellation never writes again', async () => {
    const user = userEvent.setup()
    const { fetchSpy, cancel, created } = setup(cases[1]!.context, { writeFailure: true })
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'New')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid parent')
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('New')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(cancel).toHaveBeenCalledOnce()
    expect(created).not.toHaveBeenCalled()
    expect(fetchSpy).toHaveBeenCalledOnce()
  })

  it('does not treat a failed refresh as a failed creation or retry POST', async () => {
    const user = userEvent.setup()
    const { fetchSpy, created } = setup(cases[6]!.context, { refreshFailure: true })
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'New')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(created).toHaveBeenCalledWith(501, false))
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'POST')).toHaveLength(1)
  })
})
