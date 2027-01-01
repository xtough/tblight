import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { GipfelDetail, SummitMapResponse } from '../api/types.ts'
import type { MapCanvasProps } from '../components/MapCanvas.tsx'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import * as fx from '../test/fixtures.ts'
import { requestUrl } from '../test/render.tsx'
import { SummitEditor } from './SummitEditor.tsx'

vi.mock('../components/MapCanvas.tsx', () => ({
  default: (props: MapCanvasProps) => (
    <div
      data-testid="mock-picker-canvas"
      data-siblings={props.items.map((i) => i.ID).join(',')}
      data-draft={props.draftCoords ? `${props.draftCoords.lat},${props.draftCoords.lon}` : ''}
    >
      <button
        type="button"
        onClick={() => props.onPickCoords?.({ lat: 50.918123, lon: 14.225456 })}
      >
        pick-on-modal-map
      </button>
    </div>
  ),
}))

afterEach(() => vi.unstubAllGlobals())

const detail: GipfelDetail = { ...fx.gipfelDetail, NAME2: 'Alias', GRUPPE_ID: 40, GRUPPE: 'Old group', TYP: 1, QG: 0, KINDF: 0,
  GPS_B: 0, GPS_L: 0, B: 'T', X: 'T', PRIVAT: 'T', STATUS: 2, SPERRDATAB: 46, SPERRDATBIS: 150 }

function setup(
  initial: GipfelDetail = detail,
  mapHandler?: (url: URL) => SummitMapResponse,
) {
  let createdGroup = false
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    const url = requestUrl(input)
    if (request.method === 'PUT') return new Response(JSON.stringify(initial), { status: 200 })
    if (request.method === 'POST') { createdGroup = true; return new Response(JSON.stringify({ ID: 501 }), { status: 201 }) }
    if (url.pathname === '/api/gipfel/map') {
      const payload: SummitMapResponse = mapHandler
        ? mapHandler(url)
        : { total: 0, positioned: 0, unpositioned: 0, items: [], unpositioned_items: [] }
      return new Response(JSON.stringify(payload), { status: 200 })
    }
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
  const invalidationSpy = vi.spyOn(client, 'invalidateQueries')
  render(<QueryClientProvider client={client}><SummitEditor detail={initial} onCancel={cancel} onSaved={saved} /></QueryClientProvider>)
  return { fetchSpy, saved, cancel, invalidationSpy }
}

describe('summit metadata editor', () => {
  it('prefills all metadata including zeros and preserves it on a name-only edit', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup()
    expect(screen.getByRole('textbox', { name: 'Koordinaten (WGS84 — DD, DDM oder DMS)' })).toHaveValue('0.000000, 0.000000')
    expect(screen.getByRole('status')).toHaveTextContent('0.000000, 0.000000')
    expect(screen.getByRole('combobox', { name: 'Qualität' })).toHaveValue('0')
    expect(screen.getByRole('combobox', { name: 'Kinderfreundlichkeit' })).toHaveValue('0')
    await user.click(screen.getByRole('button', { name: 'Weitere Gipfelangaben' }))
    await user.click(screen.getByRole('button', { name: 'Sperrung' }))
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
    await user.click(screen.getByRole('button', { name: 'Sperrung' }))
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
    await user.click(screen.getByRole('button', { name: 'Sperrung' }))
    const start = screen.getByRole('group', { name: 'ab' })
    await user.type(within(start).getByRole('spinbutton', { name: 'Tag' }), '29')
    await user.selectOptions(within(start).getByRole('combobox', { name: 'Monat' }), '2')
    await user.click(screen.getByRole('button', { name: 'Sperrung' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('ohne Schalttag')
    expect(within(start).getByRole('spinbutton', { name: 'Tag' })).toHaveFocus()
    expect(saved).toHaveBeenCalledOnce()
    await user.click(within(start).getByRole('button', { name: 'Datum leeren' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledTimes(2))
    const request = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')[1]![0] as Request
    expect(await request.json()).toEqual({ GIPFEL: 'Schrammtorwächter', GEBIET_ID: 12, NOTIZ: 'Changed', SPERRDATAB: null })
  })

  it('parses DD, DDM, and DMS guidebook coordinates with live preview, blocks invalid input, and clears to null', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup()
    const coordInput = screen.getByRole('textbox', { name: 'Koordinaten (WGS84 — DD, DDM oder DMS)' })

    // Invalid input blocks save with localized error
    await user.clear(coordInput)
    await user.type(coordInput, '95.0, 14.0')
    expect(screen.getByRole('alert')).toHaveTextContent('-90° und 90°')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)

    // DDM with German O saves decimal degrees
    await user.clear(coordInput)
    await user.type(coordInput, "50° 54.9834' N, 14° 13.3002' O")
    expect(screen.getByRole('status')).toHaveTextContent('WGS84-Vorschau (DDM): 50.916390, 14.221670')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const put1 = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')[0]![0] as Request
    expect(await put1.json()).toEqual({
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GPS_B: 50.91639,
      GPS_L: 14.22167,
    })

    // DMS saves decimal degrees
    await user.clear(coordInput)
    await user.type(coordInput, '50° 54\' 59" N 14° 13\' 18" E')
    expect(screen.getByRole('status')).toHaveTextContent('WGS84-Vorschau (DMS): 50.916389, 14.221667')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledTimes(2))
    const put2 = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')[1]![0] as Request
    const put2Json = (await put2.json()) as { GPS_B: number; GPS_L: number }
    expect(put2Json.GPS_B).toBeCloseTo(50.9163889, 5)
    expect(put2Json.GPS_L).toBeCloseTo(14.2216667, 5)

    // Explicit clear submits null for GPS_B and GPS_L
    await user.click(screen.getByRole('button', { name: 'Koordinaten leeren' }))
    expect(coordInput).toHaveValue('')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledTimes(3))
    const put3 = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')[2]![0] as Request
    expect(await put3.json()).toEqual({
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GPS_B: null,
      GPS_L: null,
    })
  })

  it('picks coordinates via lazy modal from Tree/List mode using sibling summits and invalidates cache on Save', async () => {
    const user = userEvent.setup()
    const unpositioned: GipfelDetail = { ...detail, GPS_B: null, GPS_L: null }
    const { fetchSpy, saved, invalidationSpy } = setup(unpositioned, (url) => {
      if (url.searchParams.get('gebiet_id') === '12') {
        return { total: 1, positioned: 0, unpositioned: 1, items: [], unpositioned_items: [] }
      }
      return {
        total: 1,
        positioned: 1,
        unpositioned: 0,
        items: [
          {
            ID: 201,
            GIPFEL: 'Sibling',
            NAME2: null,
            GPS_B: 50.91,
            GPS_L: 14.21,
            H: 300,
            GIPFELTYP: 'Gipfel',
            GRUPPE_ID: null,
            GRUPPE: null,
            GEBIET_ID: 13,
            GEBIET: 'Nachbargebiet',
            REGION_ID: 1,
            REGION: 'Sächsische Schweiz',
            LAND_ID: 34,
            LAND: 'Deutschland',
            N_WEGE: 1,
            N_BEGEHUNGEN: 0,
            STATUS: 'unclimbed',
          },
        ],
        unpositioned_items: [],
      }
    })

    const coordInput = screen.getByRole('textbox', { name: 'Koordinaten (WGS84 — DD, DDM oder DMS)' })
    expect(coordInput).toHaveValue('')

    // Open picker modal, click a point, then cancel -> draft stays empty, zero PUTs
    await user.click(screen.getByRole('button', { name: 'Auf Karte wählen' }))
    const dialog1 = await screen.findByRole('dialog', { name: 'Gipfelkoordinaten auf Karte wählen' })
    await waitFor(() =>
      expect(within(dialog1).getByTestId('mock-picker-canvas')).toHaveAttribute('data-siblings', '201'),
    )
    await user.click(within(dialog1).getByRole('button', { name: 'pick-on-modal-map' }))
    await user.click(within(dialog1).getByRole('button', { name: 'Abbrechen' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(coordInput).toHaveValue('')
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)

    // Open again, pick and confirm -> fills draft without writing yet, then Save writes & invalidates gipfel cache
    await user.click(screen.getByRole('button', { name: 'Auf Karte wählen' }))
    const dialog2 = await screen.findByRole('dialog', { name: 'Gipfelkoordinaten auf Karte wählen' })
    await user.click(within(dialog2).getByRole('button', { name: 'pick-on-modal-map' }))
    await user.click(within(dialog2).getByRole('button', { name: 'Koordinaten übernehmen' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(coordInput).toHaveValue('50.918123, 14.225456')
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)

    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const put = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await put.json()).toEqual({
      GIPFEL: 'Schrammtorwächter',
      GEBIET_ID: 12,
      GPS_B: 50.918123,
      GPS_L: 14.225456,
    })
    expect(invalidationSpy).toHaveBeenCalledWith({ queryKey: ['gipfel'] })
  })
})
