import { waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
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
})
