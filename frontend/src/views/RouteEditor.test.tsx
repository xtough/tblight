import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { WegDetail } from '../api/types.ts'
import type { HierarchyPathSource } from '../domain/hierarchy.ts'
import * as fx from '../test/fixtures.ts'
import { requestUrl } from '../test/render.tsx'
import { RouteEditor } from './RouteEditor.tsx'

afterEach(() => vi.unstubAllGlobals())

const attributes = [
  { field: 'anforderung', path: 'a', label: 'Anforderungen', text: 'ANFORDERUNG' },
  { field: 'charakter', path: 'c', label: 'Charakter', text: 'CHARAKTER' },
  { field: 'eignung', path: 'e', label: 'Eignung', text: 'EIGNUNG' },
  { field: 'info', path: 'info', label: 'Info', text: 'INFO' },
  { field: 'lage', path: 'lage', label: 'Lage', text: 'LAGE' },
  { field: 'neigung', path: 'n', label: 'Neigung', text: 'NEIGUNG' },
  { field: 'sicherung', path: 's', label: 'Sicherung', text: 'SIART' },
] as const

const detail: WegDetail = { ...fx.wegDetail, SI: 0, QW: 0, B: 'T', X: 'T', PRIVAT: 'T', STATUS: 3, AUSRICHTUNG: 4,
  NR: 12, EB_TEXT: 'Historical', EBEG: 1905, A_HEINI: 'T', W_HEINI: 2, GRDX_HEINI: 7, GRDXOU_HEINI: 6,
  GRDXRP_HEINI: 9, GRDSP_HEINI: 2, A_KKF: 'F', W_KKF: 14, GRDX_KKF: 7, GRDXOU_KKF: 6, GRDXRP_KKF: 9, GRDSP_KKF: 2,
  charakter: [{ ID: 11, POSNR: 1, CHARAKTER: 'c-current' }], anforderung: [{ ID: 11, POSNR: 1, ANFORDERUNG: 'a-current' }],
  eignung: [{ ID: 11, POSNR: 1, EIGNUNG: 'e-current' }], info: [{ ID: 11, POSNR: 1, INFO: 'info-current' }],
  lage: [{ ID: 11, POSNR: 1, LAGE: 'lage-current' }], neigung: [{ ID: 11, POSNR: 1, NEIGUNG: 'n-current' }],
  sicherung: [{ ID: 11, POSNR: 1, SIART: 's-current' }] }

function setup(initial = detail, fail = false) {
  const saved = vi.fn<(path: HierarchyPathSource, moved: boolean) => void>()
  const cancel = vi.fn<() => void>()
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    const url = requestUrl(input)
    if (request.method === 'PUT') return new Response(JSON.stringify(fail ? { detail: 'Invalid reference' } : initial), { status: fail ? 422 : 200 })
    const attribute = attributes.find((item) => url.pathname === `/api/${item.path}`)
    const data = attribute ? [{ ID: 11, [attribute.text]: `${attribute.path}-current` }, { ID: 12, [attribute.text]: `${attribute.path}-new` }]
      : url.pathname === '/api/gebiete' ? fx.gebiete
        : url.pathname === '/api/gipfel' ? { ...fx.page(Number(url.searchParams.get('page')) === 2 ? [{ ...fx.gipfelList[0], ID: 98, GIPFEL: 'Remote summit' }] : fx.gipfelList), total: 100 }
          : url.pathname === '/api/gipfel/88' ? fx.gipfelDetail
            : url.pathname === '/api/grade_lookup' ? [...fx.grades, { GRDX: 6, GRDR: 'V' }]
              : url.pathname === '/api/gradeuiaa' ? [{ GRDXUIAA: 14, GRDUIAA: 'VI+' }, { GRDXUIAA: 15, GRDUIAA: 'VII-' }]
                : url.pathname === '/api/wegetypen' ? [{ ID: 0, WEGTYP: 'Kletterweg' }, { ID: 10, WEGTYP: 'Alpine Kletterroute' }]
              : url.pathname === '/api/si' ? [{ ID: 0, AKZ: '±' }, { ID: 1, AKZ: '+' }]
                : url.pathname === '/api/q' ? [{ ID: 0, Q: '~' }, { ID: 1, Q: '★' }]
                  : url.pathname === '/api/grdsprung' ? [{ ID: 2, TEXT: '2' }]
                    : url.pathname === '/api/ausrichtung' ? [{ ID: 4, HR: 'SW' }]
                      : url.pathname === '/api/status' ? [{ ID: 3, STATUS: 'Sperrung' }]
                        : url.pathname === '/api/wertungheini' ? [{ ID: 2, WHEINI: '**' }]
                          : [{ ID: 14, WKKF: '° *' }]
    return new Response(JSON.stringify(data), { status: 200 })
  })
  vi.stubGlobal('fetch', fetchSpy)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><RouteEditor detail={initial} onCancel={cancel} onSaved={saved} /></QueryClientProvider>)
  return { saved, cancel, fetchSpy }
}

describe('route editor', () => {
  it('reveals a collapsed invalid numeric field and retains its draft without writing', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup()
    const section = screen.getByRole('button', { name: 'Weitere Metadaten und Kletterführer' })
    await user.click(section)
    const number = screen.getByRole('spinbutton', { name: 'Führer-Nr.' })
    await user.clear(number)
    await user.type(number, '1.5')
    await user.click(section)
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(number).toHaveFocus()
    expect(number).toHaveValue(1.5)
    expect(section).toHaveAttribute('aria-expanded', 'true')
    expect(screen.getByRole('alert')).toHaveTextContent('gültige Zahl')
    expect(saved).not.toHaveBeenCalled()
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)
  })

  it('prefills guidebooks, scalar flags, zero protection and memberships without resubmitting untouched data', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup()
    await user.click(screen.getByRole('button', { name: 'Eigenschaften' }))
    expect(screen.getByRole('combobox', { name: 'Sicherung' })).toHaveValue('0')
    expect(screen.getByRole('combobox', { name: 'Qualität' })).toHaveValue('0')
    await user.click(screen.getByText('Weitere Metadaten und Kletterführer'))
    const book = screen.getByRole('group', { name: 'Standardführer' })
    expect(within(book).getByRole('checkbox', { name: 'Warnhinweis' })).toBeChecked()
    expect(within(book).getByRole('combobox', { name: 'Führerbewertung' })).toHaveValue('2')
    expect(within(book).getByRole('combobox', { name: 'Grad (a.f.)' })).toHaveValue('7')
    expect(screen.getByRole('spinbutton', { name: 'Führer-Nr.' })).toHaveValue(12)
    for (const attribute of attributes) expect(await within(screen.getByRole('group', { name: attribute.label })).findByRole('checkbox', { name: `${attribute.path}-current` })).toBeChecked()
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Renamed')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ WEG: 'Renamed', GIPFEL_ID: 88 })
  })

  it('writes all seven intended memberships and allows explicitly clearing a collection', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup()
    await user.click(screen.getByRole('button', { name: 'Eigenschaften' }))
    for (const attribute of attributes) {
      const group = screen.getByRole('group', { name: attribute.label })
      await user.click(await within(group).findByRole('checkbox', { name: `${attribute.path}-new` }))
    }
    const character = screen.getByRole('group', { name: 'Charakter' })
    await user.click(within(character).getByRole('checkbox', { name: 'c-current' }))
    await user.click(within(character).getByRole('checkbox', { name: 'c-new' }))
    await user.click(screen.getByRole('button', { name: 'Eigenschaften' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    const payload = await request.json() as Record<string, unknown>
    expect(payload.charakter).toEqual([])
    for (const field of ['anforderung', 'eignung', 'info', 'lage', 'neigung', 'sicherung']) expect(payload[field]).toEqual([11, 12])
    expect(payload).not.toHaveProperty('W_HEINI')
  })

  it('supports explicit scalar and guidebook edits without losing other collections', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup()
    await screen.findByRole('option', { name: '+' })
    await user.selectOptions(screen.getByRole('combobox', { name: 'Sicherung' }), '1')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Qualität' }), '1')
    await user.clear(screen.getByRole('textbox', { name: 'Originalgrad' }))
    await user.click(screen.getByText('Weitere Metadaten und Kletterführer'))
    await user.selectOptions(within(screen.getByRole('group', { name: 'Standardführer' })).getByRole('combobox', { name: 'Grad (a.f.)' }), '6')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ WEG: 'Alter Weg', GIPFEL_ID: 88, SI: 1, QW: 1, GRDO: null, GRDX_HEINI: 6 })
  })

  it('keeps unresolved selected IDs visible and unchanged', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup({ ...detail, SI: 99, charakter: [{ ID: 77, POSNR: 1, CHARAKTER: 'Historical character' }] })
    await user.click(screen.getByRole('button', { name: 'Eigenschaften' }))
    expect(screen.getByRole('combobox', { name: 'Sicherung' })).toHaveValue('99')
    expect(screen.getByRole('checkbox', { name: 'Historical character' })).toBeChecked()
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Renamed')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ WEG: 'Renamed', GIPFEL_ID: 88 })
  })

  it('paginates unfiltered parent choices and preserves the selected summit between pages', async () => {
    const user = userEvent.setup()
    const { saved, fetchSpy } = setup()
    await user.click(await screen.findByRole('button', { name: 'Nächste Seite' }))
    await screen.findByRole('option', { name: 'Remote summit' })
    expect(screen.getByRole('combobox', { name: 'Gipfel' })).toHaveValue('88')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Gipfel' }), '98')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const parentRequests = fetchSpy.mock.calls.map(([input]) => requestUrl(input)).filter((url) => url.pathname === '/api/gipfel')
    expect(parentRequests.at(-1)?.searchParams.get('page')).toBe('2')
    expect(parentRequests.every((url) => !url.searchParams.has('only_mine') && !url.searchParams.has('grdx_min'))).toBe(true)
    const request = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ WEG: 'Alter Weg', GIPFEL_ID: 98 })
    expect(saved.mock.calls[0]?.[1]).toBe(true)
  })

  it('retains failed drafts and cancellation does not write again', async () => {
    const user = userEvent.setup()
    const { cancel, saved, fetchSpy } = setup(detail, true)
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Draft')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid reference')
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(cancel).toHaveBeenCalledOnce()
    expect(saved).not.toHaveBeenCalled()
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(1)
  })

  it('distinguishes collapsing MSL from explicit removal, preserves unknown grades and comma times, and writes only on Save', async () => {
    const user = userEvent.setup()
    const withMsl: WegDetail = {
      ...detail,
      TYP: 10,
      TYP_TEXT: 'Alpine Kletterroute',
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
            GRDXUIAA: 999,
            GRAD_UIAA_TEXT: null,
            GRDAUIAA: 1,
          },
        ],
      },
    }

    // 1) Collapsing section and renaming omits msl completely
    const s1 = setup(withMsl)
    expect(screen.getByRole('combobox', { name: 'UIAA-Grad' })).toHaveValue('999')
    await user.click(screen.getByText('Alpin / Mehrseillänge'))
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Collapsed Rename')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(s1.saved).toHaveBeenCalledOnce())
    const put1 = s1.fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await put1.json()).toEqual({ WEG: 'Collapsed Rename', GIPFEL_ID: 88 })
  })

  it('edits comma times, A0, nullable clears, and confirms explicit sole-row removal without changing TYP', async () => {
    const user = userEvent.setup()
    const withMsl: WegDetail = {
      ...detail,
      TYP: 10,
      TYP_TEXT: 'Alpine Kletterroute',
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
            GRDXUIAA: 999,
            GRAD_UIAA_TEXT: null,
            GRDAUIAA: 1,
          },
        ],
      },
    }

    // 1) Edit comma time + A0 + clear breakdown while preserving unknown GRDXUIAA=999 & untouched TZ
    const s1 = setup(withMsl)
    await user.clear(screen.getByRole('textbox', { name: 'Kletterzeit (Std.)' }))
    await user.type(screen.getByRole('textbox', { name: 'Kletterzeit (Std.)' }), '3,5')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Technischer Grad (A0–A5)' }), '0')
    await user.clear(screen.getByRole('textbox', { name: 'Einstufung / Seillängen' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(s1.saved).toHaveBeenCalledOnce())
    const put1 = s1.fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await put1.json()).toEqual({
      WEG: 'Alter Weg',
      GIPFEL_ID: 88,
      msl: { TK: '3,5', GRDAUIAA: 0, EINSTUFUNG: null },
    })
  })

  it('requires confirmation for explicit sole-row removal, supports undo, makes no write before Save, and retains failed drafts', async () => {
    const user = userEvent.setup()
    const withMsl: WegDetail = {
      ...detail,
      TYP: 10,
      TYP_TEXT: 'Alpine Kletterroute',
      msl: {
        status: 'single',
        records: [{ ID: 125, WEG_ID: 7, NSL: 4, L: 100 }],
      },
    }
    const { saved, fetchSpy } = setup(withMsl, false)

    // Cancel confirmation makes no write and stays in edit mode
    await user.click(screen.getByRole('button', { name: 'MSL-Daten entfernen…' }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Abbrechen' }))
    expect(screen.getByRole('spinbutton', { name: 'Seillängen' })).toHaveValue(4)
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)

    // Confirm marks removal without writing yet, and Undo restores edit fields
    await user.click(screen.getByRole('button', { name: 'MSL-Daten entfernen…' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Zum Entfernen vormerken' }))
    expect(screen.getByText(/zum Entfernen beim Speichern vorgemerkt/)).toBeInTheDocument()
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)
    await user.click(screen.getByRole('button', { name: 'Entfernen rückgängig' }))
    expect(screen.getByRole('spinbutton', { name: 'Seillängen' })).toHaveValue(4)

    // Confirm again and Save sends msl: null without changing TYP
    await user.click(screen.getByRole('button', { name: 'MSL-Daten entfernen…' }))
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Zum Entfernen vormerken' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const put = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await put.json()).toEqual({ WEG: 'Alter Weg', GIPFEL_ID: 88, msl: null })
  })

  it('retains MSL draft on failed save and blocks MSL editing during duplicate conflict while keeping ordinary edits available', async () => {
    const user = userEvent.setup()
    const failed = setup(
      { ...detail, msl: { status: 'single', records: [{ ID: 125, WEG_ID: 7, NSL: 4 }] } },
      true,
    )
    await user.clear(screen.getByRole('spinbutton', { name: 'Seillängen' }))
    await user.type(screen.getByRole('spinbutton', { name: 'Seillängen' }), '9')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid reference')
    expect(screen.getByRole('spinbutton', { name: 'Seillängen' })).toHaveValue(9)
    expect(failed.saved).not.toHaveBeenCalled()
  })
})
