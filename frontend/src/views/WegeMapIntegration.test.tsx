import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { SummitMapResponse } from '../api/types.ts'
import type { MapCanvasProps } from '../components/MapCanvas.tsx'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp, requestUrl } from '../test/render.tsx'

const mapCanvasMountSpy = vi.fn<(props: MapCanvasProps) => void>()

function searchParamsOf(url: string) {
  return Object.fromEntries(new URL(url, 'http://localhost').searchParams.entries())
}

vi.mock('../components/MapCanvas.tsx', () => ({
  default: (props: MapCanvasProps) => {
    mapCanvasMountSpy(props)
    return (
      <div
        data-testid="mock-map-canvas"
        data-selected={props.selectedSummitId ?? ''}
        data-pick-mode={props.pickMode ? 'true' : 'false'}
        data-draft={props.draftCoords ? `${props.draftCoords.lat},${props.draftCoords.lon}` : ''}
      >
        {props.items.map((item) => (
          <button
            key={item.ID}
            type="button"
            onClick={() => props.onSelectSummit?.(item.ID)}
          >
            marker:{item.GIPFEL}
          </button>
        ))}
        {props.pickMode ? (
          <button
            type="button"
            onClick={() => props.onPickCoords?.({ lat: 50.918123, lon: 14.225456 })}
          >
            pick-point
          </button>
        ) : null}
      </div>
    )
  },
}))

const MAP_RESPONSE: SummitMapResponse = {
  total: 2,
  positioned: 1,
  unpositioned: 1,
  items: [
    {
      ID: 88,
      GIPFEL: 'Schrammtorwächter',
      NAME2: null,
      GPS_B: 50.91639,
      GPS_L: 14.22167,
      H: 340,
      GIPFELTYP: 'Gipfel',
      GRUPPE_ID: null,
      GRUPPE: null,
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      REGION_ID: 1,
      REGION: 'Sächsische Schweiz',
      LAND_ID: 34,
      LAND: 'Deutschland',
      N_WEGE: 2,
      N_BEGEHUNGEN: 1,
      STATUS: 'led',
    },
  ],
  unpositioned_items: [
    {
      ID: 99,
      GIPFEL: 'Nebelturm',
      NAME2: null,
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      STATUS: 'unclimbed',
    },
  ],
}

function setupApi(overrides: Parameters<typeof mockApi>[0] = {}) {
  return mockApi({
    '/owner': fx.owner,
    '/laender': fx.laender,
    '/laender/34': fx.landDetail,
    '/regionen': fx.regionen,
    '/regionen/1': fx.regionDetail,
    '/gebiete': fx.gebiete,
    '/gebiete/12': fx.gebietDetail,
    '/gipfelgruppen/40': fx.gruppeDetail,
    '/gipfel/88': fx.gipfelDetail,
    '/gipfel/99': {
      ...fx.gipfelDetail,
      ID: 99,
      GIPFEL: 'Nebelturm',
      GPS_B: null,
      GPS_L: null,
    },
    '/gipfel/map': MAP_RESPONSE,
    '/grade_lookup': fx.grades,
    '/wege': fx.page(fx.wegList),
    '/wege/tree': fx.wegTree,
    '/wege/7': fx.wegDetail,
    ...overrides,
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
  mapCanvasMountSpy.mockReset()
  localStorage.clear()
})

describe('Wege map integration and detail-pane shortcuts', () => {
  it('makes zero map requests in Tree and List modes and loads map on demand with shared filters', async () => {
    const spy = setupApi()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?gebiet=12&grdmin=5&mine=1&q=Weg')

    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(mapCanvasMountSpy).not.toHaveBeenCalled()
    expect(
      spy.mock.calls.filter(([input]) => requestUrl(input).pathname === '/api/gipfel/map'),
    ).toHaveLength(0)

    // Switch to List mode -> still zero map calls
    const viewSwitch = screen.getByRole('radiogroup', { name: 'Ansicht' })
    await user.click(within(viewSwitch).getByRole('radio', { name: 'Liste' }))
    await screen.findByRole('grid', { name: 'Wege' })
    expect(mapCanvasMountSpy).not.toHaveBeenCalled()
    expect(
      spy.mock.calls.filter(([input]) => requestUrl(input).pathname === '/api/gipfel/map'),
    ).toHaveLength(0)

    // Switch to Map mode -> encodes ?view=map and forwards all active filters
    await user.click(within(viewSwitch).getByRole('radio', { name: 'Karte' }))
    await screen.findByTestId('mock-map-canvas')
    expect(currentUrl(history)).toContain('view=map')
    expect(currentUrl(history)).toContain('gebiet=12')
    expect(currentUrl(history)).toContain('grdmin=5')
    expect(currentUrl(history)).toContain('mine=1')

    const mapCalls = spy.mock.calls
      .map(([input]) => requestUrl(input))
      .filter((u) => u.pathname === '/api/gipfel/map')
    expect(mapCalls).toHaveLength(1)
    expect(mapCalls[0]!.searchParams.get('gebiet_id')).toBe('12')
    expect(mapCalls[0]!.searchParams.get('grdmin')).toBe('5')
    expect(mapCalls[0]!.searchParams.get('only_mine')).toBe('true')
    expect(mapCalls[0]!.searchParams.get('search')).toBe('Weg')
  })

  it('opens GipfelDetailPanel beside the map on marker or unpositioned click and closes on Back', async () => {
    setupApi()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?view=map&gebiet=12')

    const canvas = await screen.findByTestId('mock-map-canvas')
    await user.click(within(canvas).getByRole('button', { name: 'marker:Schrammtorwächter' }))

    await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(searchParamsOf(currentUrl(history))).toEqual({
      gebiet: '12',
      view: 'map',
      sel: 'gipfel:88',
    })
    expect(screen.getByTestId('mock-map-canvas')).toHaveAttribute('data-selected', '88')

    // Browser Back closes the detail panel while staying in Map mode
    act(() => history.back())
    await waitFor(() => expect(screen.queryByRole('complementary')).not.toBeInTheDocument())
    expect(searchParamsOf(currentUrl(history))).toEqual({ gebiet: '12', view: 'map' })

    // Selecting an unpositioned summit opens its detail panel side-by-side
    await user.click(screen.getByRole('button', { name: 'Ohne Koordinaten (1)' }))
    await user.click(screen.getByRole('button', { name: /Nebelturm/ }))
    await screen.findByRole('complementary', { name: 'Nebelturm' })
    expect(searchParamsOf(currentUrl(history))).toEqual({
      gebiet: '12',
      view: 'map',
      sel: 'gipfel:99',
    })
  })

  it('restores map view, filters, and selected summit directly from URL', async () => {
    setupApi()
    renderApp('/wege?view=map&gebiet=12&sel=gipfel%3A88')
    const canvas = await screen.findByTestId('mock-map-canvas')
    expect(canvas).toHaveAttribute('data-selected', '88')
    await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
  })

  it.each([
    {
      label: 'Land',
      startUrl: '/wege?grdmin=5&sel=land%3A34',
      paneName: 'Deutschland',
      expectedParams: { land: '34', grdmin: '5', view: 'map' },
    },
    {
      label: 'Region',
      startUrl: '/wege?sel=region%3A1',
      paneName: 'Sächsische Schweiz',
      expectedParams: { land: '34', region: '1', view: 'map' },
    },
    {
      label: 'Gebiet',
      startUrl: '/wege?mine=1&sel=gebiet%3A12',
      paneName: 'Schrammsteine',
      expectedParams: { land: '34', region: '1', gebiet: '12', mine: '1', view: 'map' },
    },
    {
      label: 'Gipfelgruppe',
      startUrl: '/wege?sel=gruppe%3A40',
      paneName: 'Gruppe am Falkenstein',
      expectedParams: { land: '34', region: '1', gebiet: '12', gruppe: '40', view: 'map' },
    },
    {
      label: 'Gipfel',
      startUrl: '/wege?sel=gipfel%3A88',
      paneName: 'Schrammtorwächter',
      expectedParams: { land: '34', region: '1', gebiet: '12', view: 'map', sel: 'gipfel:88' },
    },
  ])(
    'navigates from $label detail pane via Show on map and returns on browser Back',
    async ({ startUrl, paneName, expectedParams }) => {
      setupApi()
      const user = userEvent.setup()
      const { history } = renderApp(startUrl)

      const pane = await screen.findByRole('complementary', { name: paneName })
      const showBtn = within(pane).getByRole('button', { name: 'Auf Karte zeigen' })
      await waitFor(() => expect(showBtn).toBeEnabled())
      await user.click(showBtn)

      await screen.findByTestId('mock-map-canvas')
      expect(searchParamsOf(currentUrl(history))).toEqual(expectedParams)

      // Browser Back returns to prior view & URL
      act(() => history.back())
      await waitFor(() => expect(currentUrl(history)).toBe(startUrl))
    },
  )

  it('coordinates live click-to-place on the main map in view=map while preserving unsaved form edits', async () => {
    const spy = setupApi({
      '/gipfeltypen': [{ ID: 1, TYP: 'Gipfel' }],
      '/gipfelgruppen': [],
      '/q': [{ ID: 0, Q: '~' }],
      '/status': [{ ID: 0, STATUS: 'keine' }],
    })
    // Intercept PUT /api/gipfel/88 cleanly
    const origImpl = spy.getMockImplementation()
    spy.mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === 'PUT' && requestUrl(input).pathname === '/api/gipfel/88') {
        const body = (await input.clone().json()) as Record<string, unknown>
        return new Response(
          JSON.stringify({ ...fx.gipfelDetail, ...body }),
          { status: 200 },
        )
      }
      return origImpl!(input, init)
    })

    const user = userEvent.setup()
    renderApp('/wege?view=map&gebiet=12&sel=gipfel%3A88')

    const canvas = await screen.findByTestId('mock-map-canvas')
    const pane = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    await user.click(within(pane).getByRole('button', { name: 'Bearbeiten' }))

    // Edit name first (dirty draft)
    const nameInput = within(pane).getByRole('textbox', { name: 'Name' })
    await user.clear(nameInput)
    await user.type(nameInput, 'Schrammtorwächter (neu)')

    // Activate live pick mode on main map
    await user.click(within(pane).getByRole('button', { name: 'Auf Karte wählen' }))
    await waitFor(() => expect(canvas).toHaveAttribute('data-pick-mode', 'true'))

    // Click a point on the main map -> updates coordinates while preserving dirty name, zero PUTs yet
    await user.click(within(canvas).getByRole('button', { name: 'pick-point' }))
    expect(within(pane).getByRole('textbox', { name: 'Koordinaten (WGS84 — DD, DDM oder DMS)' })).toHaveValue(
      '50.918123, 14.225456',
    )
    expect(nameInput).toHaveValue('Schrammtorwächter (neu)')
    expect(
      spy.mock.calls.filter(([input]) => input instanceof Request && input.method === 'PUT'),
    ).toHaveLength(0)

    // Save persists both name and picked coordinates and refreshes /api/gipfel/map
    const mapCallsBefore = spy.mock.calls.filter(
      ([input]) => requestUrl(input).pathname === '/api/gipfel/map',
    ).length
    await user.click(within(pane).getByRole('button', { name: 'Speichern' }))
    await waitFor(() =>
      expect(
        spy.mock.calls.filter(([input]) => input instanceof Request && input.method === 'PUT'),
      ).toHaveLength(1),
    )
    const putReq = spy.mock.calls.find(
      ([input]) => input instanceof Request && input.method === 'PUT',
    )![0] as Request
    expect(await putReq.json()).toEqual({
      GIPFEL: 'Schrammtorwächter (neu)',
      GEBIET_ID: 12,
      GPS_B: 50.918123,
      GPS_L: 14.225456,
    })
    await waitFor(() =>
      expect(
        spy.mock.calls.filter(([input]) => requestUrl(input).pathname === '/api/gipfel/map').length,
      ).toBeGreaterThan(mapCallsBefore),
    )
  })
})
