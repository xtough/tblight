import { waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { WegDetail } from '../api/types.ts'
import * as fx from '../test/fixtures.ts'
import { mockApi, renderApp, requestUrl } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function baseHandlers(extra: Record<string, unknown> = {}) {
  return {
    '/owner': fx.owner,
    '/laender': fx.laender,
    '/regionen': fx.regionen,
    '/gebiete': fx.gebiete,
    '/grade_lookup': fx.grades,
    '/personen': fx.personen,
    '/wege/tree': fx.wegTree,
    '/wege': { total: fx.wegList.length, page: 1, page_size: 50, items: fx.wegList },
    '/gipfel/88': fx.gipfelDetail,
    '/begehungen': { total: fx.begehungList.length, page: 1, page_size: 50, items: fx.begehungList },
    '/begehungen/tree': fx.begehungTree,
    '/begehungen/zeit/2024/5/17': fx.begehungDayDetail,
    '/begehungen/501': fx.begehungDetail,
    ...extra,
  }
}

describe('Alpine / Multi-pitch detail section and inline indicators', () => {
  it('renders populated MSL metadata, A0, legacy comma times, multiline notes, and toggles collapsible section in DE and EN', async () => {
    const user = userEvent.setup()
    mockApi(
      baseHandlers({
        '/wege/7': {
          ...fx.wegDetail,
          TYP: 0,
          TYP_TEXT: 'Kletterweg',
          msl: {
            status: 'single',
            records: [
              {
                ID: 125,
                WEG_ID: 7,
                NSL: 4,
                L: 100,
                TZ: '0,25',
                TK: '3',
                TA: '1,5',
                EINSTUFUNG: '5+, 6',
                GRDXUIAA: 15,
                GRAD_UIAA_TEXT: 'VII-',
                GRDXAUIAA: 13,
                GRAD_OBL_UIAA_TEXT: 'VI',
                GRDAUIAA: 0,
                ZUSTIEG: 'Nordsteig',
                EINSTIEG: 'Rechts der Verschneidung',
                ABSTIEG: 'Abseilen\n2x50m',
                SICHERUNG: 'BH + Friends',
                APUNKT: 0,
              },
            ],
          },
        },
      }),
    )

    const { screen, unmount } = renderApp('/wege?sel=weg:7')
    const summary = await screen.findByText('Alpin / Mehrseillänge')
    const details = summary.closest('details') as HTMLDetailsElement
    expect(details.open).toBe(true)
    expect(screen.getByText('Kletterweg')).toBeInTheDocument()
    expect(screen.getByText('100 m')).toBeInTheDocument()
    expect(screen.getByText('0,25 h')).toBeInTheDocument()
    expect(screen.getByText('1,5 h')).toBeInTheDocument()
    expect(screen.getByText('VII- (VI A0)')).toBeInTheDocument()
    expect(screen.getByText('5+, 6')).toBeInTheDocument()
    expect(screen.getByText(/Abseilen\s+2x50m/)).toBeInTheDocument()

    // Keyboard / user toggle collapses and expands
    await user.click(summary)
    expect(details.open).toBe(false)
    await user.click(summary)
    expect(details.open).toBe(true)
    unmount()

    // English labels keep stored database text unchanged
    const en = renderApp('/wege?sel=weg:7', { lang: 'en' })
    expect(await en.screen.findByText('Alpine / Multi-pitch')).toBeInTheDocument()
    expect(en.screen.getByText('Approach time (hours)')).toBeInTheDocument()
    expect(en.screen.getByText('0,25 h')).toBeInTheDocument()
    expect(en.screen.getByText('VII- (VI A0)')).toBeInTheDocument()
  })

  it('shows unknown UIAA references with A0, type-only alpine routes, sparse MSL, conflicts, and hides ordinary routes', async () => {
    // 1) Unknown grade + A0
    mockApi(
      baseHandlers({
        '/wege/7': {
          ...fx.wegDetail,
          TYP: 0,
          TYP_TEXT: 'Kletterweg',
          msl: {
            status: 'single',
            records: [{ ID: 10, WEG_ID: 7, GRDXUIAA: 999, GRAD_UIAA_TEXT: null, GRDAUIAA: 0 }],
          },
        },
      }),
    )
    let app = renderApp('/wege?sel=weg:7', { lang: 'en' })
    expect(await app.screen.findByText('#999 (A0)')).toBeInTheDocument()
    app.unmount()

    // 2) Type-10 alpine route without MSL
    mockApi(
      baseHandlers({
        '/wege/7': {
          ...fx.wegDetail,
          TYP: 10,
          TYP_TEXT: 'Alpine Kletterroute',
          msl: { status: 'absent', records: [] },
        },
      }),
    )
    app = renderApp('/wege?sel=weg:7', { lang: 'en' })
    expect(await app.screen.findByText('Alpine Kletterroute')).toBeInTheDocument()
    expect(app.screen.getByText('No multi-pitch metadata recorded.')).toBeInTheDocument()
    app.unmount()

    // 3) Duplicate conflict exposes every record with IDs
    mockApi(
      baseHandlers({
        '/wege/7': {
          ...fx.wegDetail,
          TYP: 0,
          TYP_TEXT: 'Kletterweg',
          msl: {
            status: 'conflict',
            records: [
              { ID: 301, WEG_ID: 7, NSL: 11, L: 400 },
              { ID: 302, WEG_ID: 7, NSL: 8, L: 250 },
            ],
          },
        },
      }),
    )
    app = renderApp('/wege?sel=weg:7', { lang: 'en' })
    expect(await app.screen.findByText('Multiple MSL records found (2)')).toBeInTheDocument()
    expect(app.screen.getByText('MSL record #301')).toBeInTheDocument()
    expect(app.screen.getByText('MSL record #302')).toBeInTheDocument()
    expect(app.screen.getByText('400 m')).toBeInTheDocument()
    expect(app.screen.getByText('250 m')).toBeInTheDocument()
    app.unmount()

    // 4) Ordinary route (TYP=0, absent MSL) omits section
    mockApi(baseHandlers({ '/wege/7': { ...fx.wegDetail, TYP: 0, msl: { status: 'absent', records: [] } } }))
    app = renderApp('/wege?sel=weg:7', { lang: 'en' })
    expect(await app.screen.findByRole('heading', { name: 'Alter Weg' })).toBeInTheDocument()
    expect(app.screen.queryByText('Alpine / Multi-pitch')).not.toBeInTheDocument()
  })

  it('displays inline indicators across route list/tree/summit and ascent list/day/detail without per-row detail requests', async () => {
    const mpSummary = { TYP: 0, TYP_TEXT: 'Kletterweg', MSL_COUNT: 1, MSL_NSL: 11, MSL_L: 400 }
    const conflictSummary = { TYP: 10, TYP_TEXT: 'Alpine Kletterroute', MSL_COUNT: 2, MSL_NSL: null, MSL_L: null }
    const fetchSpy = mockApi(
      baseHandlers({
        '/wege/tree': (url: URL) => {
          const base = fx.wegTree(url)
          if (base.level === 'wege') {
            return {
              level: 'wege',
              items: [
                { ...base.items[0]!, ...mpSummary },
                { ...base.items[1]!, TYP: 0, MSL_COUNT: 1, MSL_NSL: null, MSL_L: null },
              ],
            }
          }
          return base
        },
        '/wege': {
          total: 2,
          page: 1,
          page_size: 50,
          items: [
            { ...fx.wegList[0]!, ...mpSummary },
            { ...fx.wegList[1]!, ...conflictSummary },
          ],
        },
        '/gipfel/88': {
          ...fx.gipfelDetail,
          wege: [
            { ...fx.gipfelDetail.wege[0]!, ...mpSummary },
            { ...fx.gipfelDetail.wege[1]!, TYP: 10, TYP_TEXT: 'Alpine Kletterroute', MSL_COUNT: 0, MSL_NSL: null, MSL_L: null },
          ],
        },
        '/begehungen': {
          total: 2,
          page: 1,
          page_size: 50,
          items: [
            { ...fx.begehungList[0]!, ...mpSummary },
            { ...fx.begehungList[1]!, ...conflictSummary },
          ],
        },
        '/begehungen/zeit/2024/5/17': {
          ...fx.begehungDayDetail,
          items: [{ ...fx.begehungDayDetail.items[0]!, ...mpSummary }],
        },
        '/begehungen/501': { ...fx.begehungDetail, ...mpSummary },
      }),
    )

    // 1) Flat route list
    let app = renderApp('/wege?view=list')
    expect(await app.screen.findByText('11 SL · 400 m')).toBeInTheDocument()
    expect(app.screen.getByText('MSL-Konflikt (2)')).toBeInTheDocument()
    expect(app.screen.getByText('Alpin')).toBeInTheDocument()
    app.unmount()

    // 2) Geographic tree routes (expand summit row in tree; sparse MSL presence identifiable)
    app = renderApp('/wege?sel=gipfel:88')
    expect(await app.screen.findByText('11 SL · 400 m')).toBeInTheDocument()
    const summitRow = app.screen
      .getAllByRole('row')
      .find((row) => row.textContent?.includes('Schrammtorwächter'))
    const chevron = Array.from(summitRow?.querySelectorAll('button') ?? []).find(
      (btn) => btn.textContent?.trim() === '▸',
    )
    expect(chevron).toBeDefined()
    await userEvent.setup().click(chevron!)
    expect(await app.screen.findByText('MSL')).toBeInTheDocument()
    app.unmount()

    // 3) Summit detail route rows
    app = renderApp('/wege?sel=gipfel:88', { lang: 'en' })
    expect(await app.screen.findByText('11 p · 400 m')).toBeInTheDocument()
    expect(app.screen.getByText('Alpine')).toBeInTheDocument()
    app.unmount()

    // 3) Flat ascent list
    app = renderApp('/begehungen?view=list')
    expect(await app.screen.findByText('11 SL · 400 m')).toBeInTheDocument()
    expect(app.screen.getByText('MSL-Konflikt (2)')).toBeInTheDocument()
    app.unmount()

    // 4) Temporal day detail
    app = renderApp('/begehungen/2024/05/17')
    expect(await app.screen.findByText('11 SL · 400 m')).toBeInTheDocument()
    app.unmount()

    // 5) Ascent detail
    app = renderApp('/begehungen/2024/05/17?beg=501', { lang: 'en' })
    await waitFor(() => expect(app.screen.getAllByText('11 p · 400 m').length).toBeGreaterThanOrEqual(2))

    // Assert zero per-row /api/wege/{id} detail requests were issued!
    const routeDetailCalls = fetchSpy.mock.calls
      .map(([input]) => requestUrl(input).pathname)
      .filter((path) => /^\/api\/wege\/\d+$/.test(path))
    expect(routeDetailCalls).toEqual([])
  })

  it('guards dirty drafts during conflict, allows ordinary edits, confirms selected duplicate deletion, recovers from errors, and resumes MSL editing', async () => {
    const user = userEvent.setup()
    let failNextDelete = true
    let routeState: WegDetail = {
      ...fx.wegDetail,
      TYP: 0,
      TYP_TEXT: 'Kletterweg',
      msl: {
        status: 'conflict',
        records: [
          { ID: 301, WEG_ID: 7, NSL: 11, L: 400 },
          { ID: 302, WEG_ID: 7, NSL: 8, L: 250 },
        ],
      },
    }

    const fetchSpy = vi.fn<typeof fetch>(async (input) => {
      const req = input as Request
      const url = requestUrl(input)
      const path = url.pathname.replace(/^\/api/, '')
      if (req.method === 'DELETE' && path === '/wege/7/msl/302') {
        if (failNextDelete) {
          failNextDelete = false
          return new Response(JSON.stringify({ detail: 'Conflict changed concurrently' }), { status: 409 })
        }
        routeState = {
          ...routeState,
          msl: { status: 'single', records: [routeState.msl.records[0]!] },
        }
        return new Response(JSON.stringify({ deleted: { MSL: 1 } }), { status: 200 })
      }
      if (req.method === 'PUT' && path === '/wege/7') {
        const body = (await req.clone().json()) as { WEG: string }
        routeState = { ...routeState, WEG: body.WEG }
        return new Response(JSON.stringify(routeState), { status: 200 })
      }
      const listSummary =
        routeState.msl.status === 'conflict'
          ? { TYP: 0, TYP_TEXT: 'Kletterweg', MSL_COUNT: 2, MSL_NSL: null, MSL_L: null }
          : { TYP: 0, TYP_TEXT: 'Kletterweg', MSL_COUNT: 1, MSL_NSL: 11, MSL_L: 400 }
      const map: Record<string, unknown> = {
        ...baseHandlers(),
        '/wege/7': routeState,
        '/wege': { total: 1, page: 1, page_size: 50, items: [{ ...fx.wegList[0]!, WEG: routeState.WEG, ...listSummary }] },
        '/gipfel': fx.page(fx.gipfelList),
        '/wegetypen': [{ ID: 0, WEGTYP: 'Kletterweg' }, { ID: 10, WEGTYP: 'Alpine Kletterroute' }],
        '/gradeuiaa': [{ GRDXUIAA: 14, GRDUIAA: 'VI+' }],
        '/q': [], '/si': [], '/grdsprung': [], '/ausrichtung': [], '/status': [],
        '/wertungheini': [], '/wertungkkf': [], '/a': [], '/c': [], '/e': [], '/info': [], '/lage': [], '/n': [], '/s': [],
      }
      if (path in map) {
        const entry = map[path]
        const data = typeof entry === 'function' ? (entry as (u: URL) => unknown)(url) : entry
        return new Response(JSON.stringify(data), { status: 200, headers: { 'Content-Type': 'application/json' } })
      }
      return new Response(JSON.stringify({ detail: 'Not Found' }), { status: 404 })
    })
    vi.stubGlobal('fetch', fetchSpy)

    const { screen } = renderApp('/wege?view=list&sel=weg:7')
    expect(await screen.findByText('MSL-Konflikt (2)')).toBeInTheDocument()
    expect(screen.getByText('MSL-Datensatz #301')).toBeInTheDocument()
    expect(screen.getByText('MSL-Datensatz #302')).toBeInTheDocument()

    // Enter Edit mode during conflict: MSL editing is blocked, ordinary edits stay available, dirty Cancel is guarded
    await user.click(screen.getByRole('button', { name: 'Bearbeiten' }))
    expect(await screen.findByText(/MSL-Bearbeitung ist wegen doppelter MSL-Datensätze gesperrt/)).toBeInTheDocument()
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Draft Name')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    const guardDialog = await screen.findByRole('dialog')
    await user.click(within(guardDialog).getByRole('button', { name: 'Weiter bearbeiten' }))
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft Name')

    // Ordinary route edit succeeds without sending msl
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Draft Name' })).toBeInTheDocument())
    const putReq = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await putReq.json()).toEqual({ WEG: 'Draft Name', GIPFEL_ID: 88 })

    // Cancel duplicate deletion makes ZERO DELETE requests
    await user.click(screen.getByRole('button', { name: 'Datensatz #302 löschen' }))
    let delDialog = await screen.findByRole('dialog')
    await user.click(within(delDialog).getByRole('button', { name: 'Abbrechen' }))
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'DELETE')).toHaveLength(0)

    // Confirm -> first attempt fails with 409, dialog remains recoverable -> retry succeeds and refreshes indicators
    await user.click(screen.getByRole('button', { name: 'Datensatz #302 löschen' }))
    delDialog = await screen.findByRole('dialog')
    await user.click(within(delDialog).getByRole('button', { name: 'Datensatz endgültig löschen' }))
    expect(await within(delDialog).findByRole('alert')).toHaveTextContent('Conflict changed concurrently')

    await user.click(within(delDialog).getByRole('button', { name: 'Datensatz endgültig löschen' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    const deletes = fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'DELETE')
    expect(deletes).toHaveLength(2)
    expect(requestUrl(deletes[1]![0]).pathname).toBe('/api/wege/7/msl/302')

    // Detail and flat-list inline indicator refreshed to single record (11 SL · 400 m)
    expect(await screen.findByText('11 SL · 400 m')).toBeInTheDocument()
    expect(screen.queryByText('MSL-Konflikt (2)')).not.toBeInTheDocument()

    // Normal MSL editing resumes once one row remains
    await user.click(screen.getByRole('button', { name: 'Bearbeiten' }))
    expect(await screen.findByRole('spinbutton', { name: 'Seillängen' })).toHaveValue(11)
  })

  it('refreshes route and ascent indicators across edit and removal while preserving filters/page/selection, DE/EN, and offline-only requests', async () => {
    const user = userEvent.setup()
    let mslState: WegDetail['msl'] = {
      status: 'single',
      records: [{ ID: 50, WEG_ID: 7, NSL: 11, L: 400 }],
    }
    const fetchSpy = vi.fn<typeof fetch>(async (input) => {
      const req = input as Request
      const url = requestUrl(input)
      const path = url.pathname.replace(/^\/api/, '')
      if (req.method === 'PUT' && path === '/wege/7') {
        const body = (await req.clone().json()) as { msl?: { NSL?: number | null; L?: number | null } | null }
        if (body.msl === null) {
          mslState = { status: 'absent', records: [] }
        } else if (body.msl) {
          const cur = mslState.records[0] ?? { ID: 50, WEG_ID: 7 }
          mslState = {
            status: 'single',
            records: [{ ...cur, ...body.msl }],
          }
        }
        return new Response(
          JSON.stringify({ ...fx.wegDetail, TYP: 10, TYP_TEXT: 'Alpine Kletterroute', msl: mslState }),
          { status: 200 },
        )
      }
      const summary =
        mslState.status === 'single'
          ? { TYP: 10, TYP_TEXT: 'Alpine Kletterroute', MSL_COUNT: 1, MSL_NSL: mslState.records[0]?.NSL ?? null, MSL_L: mslState.records[0]?.L ?? null }
          : { TYP: 10, TYP_TEXT: 'Alpine Kletterroute', MSL_COUNT: 0, MSL_NSL: null, MSL_L: null }
      const map: Record<string, unknown> = {
        ...baseHandlers(),
        '/wege/7': { ...fx.wegDetail, TYP: 10, TYP_TEXT: 'Alpine Kletterroute', msl: mslState },
        '/wege': { total: 60, page: Number(url.searchParams.get('page') ?? 1), page_size: 50, items: [{ ...fx.wegList[0]!, ...summary }] },
        '/gipfel': fx.page(fx.gipfelList),
        '/gipfel/88': { ...fx.gipfelDetail, wege: [{ ...fx.gipfelDetail.wege[0]!, ...summary }] },
        '/begehungen': { total: 1, page: 1, page_size: 50, items: [{ ...fx.begehungList[0]!, ...summary }] },
        '/begehungen/zeit/2024/5/17': { ...fx.begehungDayDetail, items: [{ ...fx.begehungDayDetail.items[0]!, ...summary }] },
        '/begehungen/501': { ...fx.begehungDetail, ...summary },
        '/wegetypen': [{ ID: 0, WEGTYP: 'Kletterweg' }, { ID: 10, WEGTYP: 'Alpine Kletterroute' }],
        '/gradeuiaa': [{ GRDXUIAA: 14, GRDUIAA: 'VI+' }],
        '/q': [], '/si': [], '/grdsprung': [], '/ausrichtung': [], '/status': [],
        '/wertungheini': [], '/wertungkkf': [], '/a': [], '/c': [], '/e': [], '/info': [], '/lage': [], '/n': [], '/s': [],
      }
      if (path in map) {
        const entry = map[path]
        const data = typeof entry === 'function' ? (entry as (u: URL) => unknown)(url) : entry
        return new Response(JSON.stringify(data), { status: 200, headers: { 'Content-Type': 'application/json' } })
      }
      return new Response(JSON.stringify({ detail: 'Not Found' }), { status: 404 })
    })
    vi.stubGlobal('fetch', fetchSpy)

    const { screen, history } = renderApp('/wege?view=list&gebiet=12&page=2&sel=weg:7', { lang: 'en' })
    expect(await screen.findByText('11 p · 400 m')).toBeInTheDocument()

    // Edit MSL pitches and length -> detail and list refresh while preserving filters/page/selection
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    const pitchesInput = await screen.findByRole('spinbutton', { name: 'Pitches' })
    await user.clear(pitchesInput)
    await user.type(pitchesInput, '14')
    const lengthInput = screen.getByRole('spinbutton', { name: 'Climbing length (m)' })
    await user.clear(lengthInput)
    await user.type(lengthInput, '480')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText('14 p · 480 m')).toBeInTheDocument()
    const params = new URLSearchParams(history.location.search)
    expect(params.get('gebiet')).toBe('12')
    expect(params.get('page')).toBe('2')
    expect(params.get('sel')).toBe('weg:7')

    // Switch to DE -> indicator updates immediately while keeping URL/context
    await user.click(screen.getByRole('radio', { name: 'Deutsch' }))
    expect(await screen.findByText('14 SL · 480 m')).toBeInTheDocument()

    // Navigate to Ascents view -> refreshed indicator visible in ascent list
    await user.click(screen.getByRole('link', { name: 'Begehungen' }))
    await user.click(await screen.findByRole('radio', { name: 'Liste' }))
    expect(await screen.findByText('14 SL · 480 m')).toBeInTheDocument()

    // Navigate back to route detail and explicitly remove MSL -> indicator disappears while Alpine stays
    await user.click(screen.getByRole('link', { name: 'Gebiete & Wege' }))
    await user.click(await screen.findByRole('radio', { name: 'Liste' }))
    await user.click(await screen.findByText('Alter Weg'))
    await user.click(await screen.findByRole('button', { name: 'Bearbeiten' }))
    await user.click(await screen.findByRole('button', { name: 'MSL-Daten entfernen…' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Zum Entfernen vormerken' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(screen.queryByText('14 SL · 480 m')).not.toBeInTheDocument())
    expect(screen.getByText('Alpin')).toBeInTheDocument()

    // Verify all requests stayed strictly same-origin /api/* (offline safe)
    for (const [input] of fetchSpy.mock.calls) {
      const url = requestUrl(input)
      expect(url.origin).toBe(window.location.origin)
      expect(url.pathname.startsWith('/api/')).toBe(true)
    }
  })
})
