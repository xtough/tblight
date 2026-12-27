import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { GipfelDetail } from '../api/types.ts'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import * as fx from '../test/fixtures.ts'
import { requestUrl } from '../test/render.tsx'
import { SummitEditor } from './SummitEditor.tsx'

afterEach(() => vi.unstubAllGlobals())

const detail: GipfelDetail = { ...fx.gipfelDetail, NAME2: 'Alias', GRUPPE_ID: 40, GRUPPE: 'Old group', TYP: 1, QG: 0, KINDF: 0,
  GPS_B: 0, GPS_L: 0, B: 'T', X: 'T', PRIVAT: 'T', STATUS: 2, SPERRDATAB: 46, SPERRDATBIS: 150 }

function setup(initial: GipfelDetail = detail) {
  let createdGroup = false
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    const url = requestUrl(input)
    if (request.method === 'PUT') return new Response(JSON.stringify(initial), { status: 200 })
    if (request.method === 'POST') { createdGroup = true; return new Response(JSON.stringify({ ID: 501 }), { status: 201 }) }
    const data = url.pathname === '/api/gebiete' ? [...fx.gebiete, { ...fx.gebiete[0], ID: 14, GEBIET: 'Destination' }]
      : url.pathname === '/api/gipfelgruppen' ? (Number(url.searchParams.get('gebiet_id')) === 14 ? [{ ID: 41, GRUPPE: 'New group', GEBIET_ID: 14 }]
        : [{ ID: 40, GRUPPE: 'Old group', GEBIET_ID: 12 }, ...(createdGroup ? [{ ID: 501, GRUPPE: 'Created group', GEBIET_ID: 12 }] : [])])
        : url.pathname === '/api/gipfeltypen' ? [{ ID: 1, TYP: 'Gipfel' }]
          : url.pathname === '/api/status' ? [{ ID: 0, STATUS: 'keine' }, { ID: 2, STATUS: 'zeitweilig' }]
            : [{ ID: 0, Q: '~' }, { ID: 1, Q: '★' }]
    return new Response(JSON.stringify(data), { status: 200 })
  })
  vi.stubGlobal('fetch', fetchSpy)
  const saved = vi.fn<(path: HierarchyPathSource, moved: boolean) => void>()
  const cancel = vi.fn<() => void>()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><SummitEditor detail={initial} onCancel={cancel} onSaved={saved} /></QueryClientProvider>)
  return { fetchSpy, saved, cancel }
}

describe('summit metadata editor', () => {
  it('prefills all metadata including zeros and preserves it on a name-only edit', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup()
    expect(screen.getByRole('spinbutton', { name: 'Breitengrad' })).toHaveValue(0)
    expect(screen.getByRole('spinbutton', { name: 'Längengrad' })).toHaveValue(0)
    expect(screen.getByRole('combobox', { name: 'Qualität' })).toHaveValue('0')
    expect(screen.getByRole('combobox', { name: 'Kinderfreundlichkeit' })).toHaveValue('0')
    expect(screen.getAllByRole('checkbox').every((box) => (box as HTMLInputElement).checked)).toBe(true)
    const start = screen.getByRole('group', { name: 'ab' })
    expect(within(start).getByRole('spinbutton', { name: 'Tag' })).toHaveValue(15)
    expect(within(start).getByRole('combobox', { name: 'Monat' })).toHaveValue('2')
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Renamed')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ GIPFEL: 'Renamed', GEBIET_ID: 12 })
  })

  it('requires clearing or replacing an incompatible group before moving area', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup()
    await screen.findByRole('option', { name: 'Destination' })
    await user.selectOptions(screen.getByRole('combobox', { name: 'Gebiet' }), '14')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Gruppe ausdrücklich leeren')
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)
    await user.click(screen.getByRole('button', { name: 'Gruppe leeren' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ GIPFEL: 'Schrammtorwächter', GEBIET_ID: 14, GRUPPE_ID: null })
  })

  it('creates a group inline without losing the summit draft or deleting it on cancellation', async () => {
    const user = userEvent.setup()
    const { fetchSpy, cancel } = setup()
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Draft summit')
    await user.click(screen.getByRole('button', { name: '+ Gipfelgruppe' }))
    await user.type(screen.getByRole('textbox', { name: 'Name der neuen Gruppe' }), 'Created group')
    expect(screen.getByText(/bleibt auch beim Abbrechen/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Gruppe anlegen' }))
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Gipfelgruppe' })).toHaveValue('501'))
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft summit')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(cancel).toHaveBeenCalledOnce()
    const writes = fetchSpy.mock.calls.filter(([input]) => (input as Request).method !== 'GET')
    expect(writes).toHaveLength(1)
    expect(await (writes[0]![0] as Request).json()).toEqual({ GRUPPE: 'Created group', GEBIET_ID: 12 })
  })

  it('writes wrap-around and partial recurring bounds without a calendar year', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup()
    const end = screen.getByRole('group', { name: 'bis' })
    await user.clear(within(end).getByRole('spinbutton', { name: 'Tag' }))
    await user.type(within(end).getByRole('spinbutton', { name: 'Tag' }), '14')
    await user.selectOptions(within(end).getByRole('combobox', { name: 'Monat' }), '2')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ GIPFEL: 'Schrammtorwächter', GEBIET_ID: 12, SPERRDATBIS: 45 })
    await user.click(within(screen.getByRole('group', { name: 'ab' })).getByRole('button', { name: 'Datum leeren' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledTimes(2))
    const second = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')[1]![0] as Request
    expect(await second.json()).toEqual({ GIPFEL: 'Schrammtorwächter', GEBIET_ID: 12, SPERRDATAB: null, SPERRDATBIS: 45 })
  })

  it('rejects leap day and preserves invalid legacy bounds on unrelated edits', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup({ ...detail, SPERRDATAB: 366 })
    await user.clear(screen.getByRole('textbox', { name: 'Notiz' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Changed')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const first = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await first.json()).toEqual({ GIPFEL: 'Schrammtorwächter', GEBIET_ID: 12, NOTIZ: 'Changed' })
    const start = screen.getByRole('group', { name: 'ab' })
    await user.type(within(start).getByRole('spinbutton', { name: 'Tag' }), '29')
    await user.selectOptions(within(start).getByRole('combobox', { name: 'Monat' }), '2')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('ohne Schalttag')
    expect(saved).toHaveBeenCalledOnce()
    await user.click(within(start).getByRole('button', { name: 'Datum leeren' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledTimes(2))
    const request = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')[1]![0] as Request
    expect(await request.json()).toEqual({ GIPFEL: 'Schrammtorwächter', GEBIET_ID: 12, NOTIZ: 'Changed', SPERRDATAB: null })
  })
})
