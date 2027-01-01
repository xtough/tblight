import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BegehungDetail, BegehungInput } from '../api/types.ts'
import * as fx from '../test/fixtures.ts'
import { currentUrl, renderApp, requestUrl } from '../test/render.tsx'

afterEach(() => vi.unstubAllGlobals())
const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } })

function api({ fail = false, historical = false, uncertain = false }: { fail?: boolean; historical?: boolean; uncertain?: boolean } = {}) {
  let record: BegehungDetail = { ...fx.begehungDetail, ...(historical || uncertain ? { DU: 'T', DU_TEXT: 'Sommer 2024', BEG_GUID: 'legacy-source', ...(historical ? { DATUM: null } : {}) } : {}) }
  let dayReordered = false
  const spy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    const url = requestUrl(input)
    if (request.method !== 'GET') {
      if (fail) return new Response(JSON.stringify({ detail: 'Write refused' }), { status: 422 })
      if (url.pathname === '/api/seilschaft/reorder') {
        record = { ...record, seilschaft: record.seilschaft.toReversed() }
        return json({ parent_id: 501, ordered_ids: record.seilschaft.map((row) => row.ID) })
      }
      if (url.pathname === '/api/begehungen/reorder') { dayReordered = true; return json({ datum: '2024-05-17', ordered_ids: [502, 501] }) }
      if (request.method === 'DELETE') return json({ deleted: true })
      const payload = await request.clone().json() as BegehungInput
      record = { ...record, ...payload, ID: 501, seilschaft: fx.begehungDetail.seilschaft }
      return json(record)
    }
    const handlers: Record<string, unknown> = {
      '/owner': fx.owner, '/personen': fx.personen, '/laender': fx.laender,
      '/regionen': fx.regionen, '/gebiete': fx.gebiete, '/gipfel': fx.page(fx.gipfelList),
      '/gipfel/88': fx.gipfelDetail, '/wege': fx.page(fx.wegList), '/wege/tree': fx.wegTree(url),
      '/wege/7': fx.wegDetail, '/begehungen': fx.page(fx.begehungList),
      '/begehungen/501': record, '/begehungen/tree': fx.begehungTree(url),
      '/begehungen/zeit/2024/5/17': { ...fx.begehungDayDetail, items: dayReordered ? fx.begehungDayDetail.items.toReversed() : fx.begehungDayDetail.items },
      '/begehungen/zeit/2024/5/18': { ...fx.begehungDayDetail, DATUM: '2024-05-18' },
      '/begart': [{ ID: 1, ART: 'Vorstieg', V: 'T' }, { ID: 2, ART: 'Nachstieg', V: 'F' }],
      '/begstil': [{ ID: 1, STIL: 'af', BEWERTUNG: 1 }], '/grade_lookup': fx.grades,
    }
    return json(handlers[url.pathname.replace(/^\/api/, '')] ?? {})
  })
  vi.stubGlobal('fetch', spy)
  return spy
}

const writes = (spy: ReturnType<typeof api>) => spy.mock.calls.map(([input]) => input as Request).filter((request) => request.method !== 'GET')

describe('dual-entry ascent CRUD', () => {
  it('persists day ascent order with date scope and refreshes the committed day', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024/05/17?all=1')
    await user.click(await screen.findByRole('button', { name: 'Westkante verschieben' }))
    await user.keyboard('{Enter}{ArrowUp}{Enter}')
    await screen.findByText('Reihenfolge gespeichert.')
    expect(requestUrl(writes(spy)[0]!).pathname).toBe('/api/begehungen/reorder')
    expect(await writes(spy)[0]!.clone().json()).toEqual({ id: 502, anchor_id: 501, placement: 'before', datum: '2024-05-17' })
    const grid = screen.getByRole('grid', { name: 'Begehungen dieses Tages' })
    await waitFor(() => expect(within(grid).getAllByRole('row')[1]).toHaveTextContent('Westkante'))
    expect(currentUrl(history)).toBe('/begehungen/2024/05/17?all=1')
  })

  it('persists participant positions without replacing IDs/metadata and refreshes live caches', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { queryClient } = renderApp('/begehungen/2024/05/17?beg=501')
    const invalidation = vi.spyOn(queryClient, 'invalidateQueries')
    await user.click(await screen.findByRole('button', { name: 'Erika Berg verschieben' }))
    await user.keyboard('{Enter}{ArrowUp}{Enter}')
    await screen.findByText('Reihenfolge gespeichert.')
    expect(requestUrl(writes(spy)[0]!).pathname).toBe('/api/seilschaft/reorder')
    expect(await writes(spy)[0]!.clone().json()).toEqual({ id: 2, anchor_id: 1, placement: 'before', parent_id: 501 })
    const grid = screen.getByRole('grid', { name: 'Seilschaft' })
    await waitFor(() => expect(within(grid).getAllByRole('row')[1]).toHaveTextContent('Erika Berg'))
    expect(queryClient.getQueryData<BegehungDetail>(['begehungen', 'detail', 501])?.seilschaft.map((row) => row.ID)).toEqual([2, 1])
    expect(invalidation).toHaveBeenCalledWith(expect.objectContaining({ queryKey: ['personen'] }))
    expect(invalidation).toHaveBeenCalledWith(expect.objectContaining({ queryKey: ['stats'] }))
  })

  it('disables historical editing without inventing a date and still permits safe deletion', async () => {
    const spy = api({ historical: true })
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024/05/17?beg=501')
    const dialog = await screen.findByRole('dialog')
    expect(await within(dialog).findByRole('button', { name: 'Bearbeiten' })).toBeDisabled()
    expect(within(dialog).getByText(/Ohne gültiges exaktes Datum/)).toBeInTheDocument()
    expect(within(dialog).getByRole('heading', { level: 2 })).toHaveTextContent('Sommer 2024')
    expect(screen.queryByLabelText('Datum')).not.toBeInTheDocument()
    await user.click(within(dialog).getByRole('button', { name: 'Löschen' }))
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(writes(spy)).toHaveLength(0)
    await user.click(within(dialog).getByRole('button', { name: 'Löschen' }))
    await user.click(screen.getByRole('button', { name: 'Löschen bestätigen' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen/2024/05/17'))
    expect(writes(spy).map((request) => request.method)).toEqual(['DELETE'])
  })

  it('locks uncertain exact dates and omits historical/source metadata from note writes', async () => {
    const spy = api({ uncertain: true })
    const user = userEvent.setup()
    renderApp('/begehungen/2024/05/17?beg=501')
    const dialog = await screen.findByRole('dialog')
    await user.click(await within(dialog).findByRole('button', { name: 'Bearbeiten' }))
    expect(screen.getByLabelText('Datum')).toHaveAttribute('readonly')
    expect(screen.getByRole('button', { name: 'Heute' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Zuletzt verwendetes Datum' })).toBeDisabled()
    expect(screen.getAllByText('Sommer 2024')).toHaveLength(2)
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), ' Preserved')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(screen.queryByRole('textbox', { name: 'Notiz' })).not.toBeInTheDocument())
    expect(await writes(spy)[0]!.clone().json()).toEqual({ WEG_ID: 7, DATUM: '2024-05-17', NOTIZ: 'Schönes Wetter Preserved' })
    expect(within(await screen.findByRole('dialog')).getByRole('heading', { level: 2 })).toHaveTextContent('Sommer 2024')
  })

  it('shares only successful date/team choices from route to day without notes or overrides', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?sel=weg%3A7')
    await user.click(await screen.findByRole('button', { name: '+ Begehung' }))
    expect(screen.getByRole('button', { name: 'Zuletzt verwendetes Datum' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Letzte Seilschaft wiederholen' })).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Datum'), { target: { value: '2024-05-18' } })
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(currentUrl(history)).toContain('beg=501'))
    act(() => history.push('/begehungen/2024/05/17?all=1'))
    await user.click(await screen.findByRole('button', { name: '+ Begehung' }))
    expect(screen.getByLabelText('Datum')).toHaveValue('2024-05-17')
    await user.click(screen.getByRole('button', { name: 'Zuletzt verwendetes Datum' }))
    expect(screen.getByLabelText('Datum')).toHaveValue('2024-05-18')
    await user.click(screen.getByRole('button', { name: 'Letzte Seilschaft wiederholen' }))
    expect(screen.getAllByRole('combobox', { name: 'Person' }).map((input) => (input as HTMLSelectElement).value)).toEqual(['83', '5'])
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    for (const button of screen.getAllByRole('button', { name: 'Notiz und manueller Grad' })) await user.click(button)
    expect(screen.getAllByRole('textbox', { name: 'Notiz zum Seilschaftsmitglied' }).map((input) => (input as HTMLTextAreaElement).value)).toEqual(['', ''])
    expect(screen.getAllByRole('checkbox', { name: 'Gespeicherten/manuellen Grad verwenden' }).every((input) => !(input as HTMLInputElement).checked)).toBe(true)
    expect(screen.getByRole('textbox', { name: 'Notiz' })).toHaveValue('')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Weg' }), '7')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(writes(spy)).toHaveLength(2))
    const payload = await writes(spy)[1]!.clone().json() as BegehungInput
    expect(payload.seilschaft?.every((row) => !('GRDXBEG' in row))).toBe(true)
    await waitFor(() => expect(screen.queryByRole('textbox', { name: 'Notiz' })).not.toBeInTheDocument())
  })

  it('does not remember failed or cancelled drafts', async () => {
    api({ fail: true })
    const user = userEvent.setup()
    renderApp('/wege?sel=weg%3A7')
    await user.click(await screen.findByRole('button', { name: '+ Begehung' }))
    fireEvent.change(screen.getByLabelText('Datum'), { target: { value: '2024-05-18' } })
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await screen.findByText('Write refused')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    await user.click(await screen.findByRole('button', { name: 'Änderungen verwerfen' }))
    await user.click(await screen.findByRole('button', { name: '+ Begehung' }))
    expect(screen.getByRole('button', { name: 'Zuletzt verwendetes Datum' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Letzte Seilschaft wiederholen' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Heute' }))
    const date = new Date()
    expect(screen.getByLabelText('Datum')).toHaveValue(`${String(date.getFullYear()).padStart(4, '0')}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`)
  })

  it.each(['route', 'day'])('creates from %s, prefills context, selects the result and refreshes related caches', async (entry) => {
    const spy = api()
    const user = userEvent.setup()
    const startUrl = entry === 'route' ? '/wege?sel=weg%3A7' : '/begehungen/2024/05/17?all=1'
    const { history, queryClient } = renderApp(startUrl)
    queryClient.setQueryData(['wege', 'detail', 7], fx.wegDetail)
    const invalidation = vi.spyOn(queryClient, 'invalidateQueries')
    const pane = await screen.findByRole('complementary')
    await user.click(within(pane).getByRole('button', { name: '+ Begehung' }))
    expect(entry === 'route' ? screen.getByRole('combobox', { name: 'Weg' }) : screen.getByLabelText('Datum')).toHaveValue(entry === 'route' ? '7' : '2024-05-17')
    await screen.findByRole('option', { name: 'Vorstieg' })
    await user.selectOptions(screen.getByRole('combobox', { name: 'Weg' }), '7')
    fireEvent.change(screen.getByLabelText('Datum'), { target: { value: '2024-05-17' } })
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Logged')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(currentUrl(history)).toContain('beg=501'))
    expect(await writes(spy)[0]!.clone().json()).toEqual({ WEG_ID: 7, DATUM: '2024-05-17', NOTIZ: 'Logged', seilschaft: [{ PERSON_ID: 83, ART: 1, STIL: null, VERSUCH: 'F', NOTIZ: null }] })
    expect(currentUrl(history)).toContain(entry === 'route' ? '/begehungen?' : '/begehungen/2024/05/17?all=1')
    expect(invalidation).toHaveBeenCalledWith(expect.objectContaining({ queryKey: ['wege'] }))
    expect(invalidation).toHaveBeenCalledWith(expect.objectContaining({ queryKey: ['begehungen'] }))
    expect(await screen.findByRole('dialog')).toHaveTextContent('Logged')
    act(() => history.back())
    await waitFor(() => expect(currentUrl(history)).toBe(startUrl))
    await screen.findByRole('complementary')
  })

  it.each(['route', 'day'])('opens existing ascent links from %s and edits through the same detail editor', async (entry) => {
    const spy = api()
    const user = userEvent.setup()
    renderApp(entry === 'route' ? '/wege?sel=weg%3A7' : '/begehungen/2024/05/17')
    const table = await screen.findByRole(entry === 'route' ? 'table' : 'grid', { name: entry === 'route' ? 'Begehungen des Weges' : 'Begehungen dieses Tages' })
    await user.click(within(table).getAllByRole('row')[1]!)
    const dialog = await screen.findByRole('dialog')
    await user.click(await within(dialog).findByRole('button', { name: 'Bearbeiten' }))
    expect(screen.getByLabelText('Datum')).toHaveValue('2024-05-17')
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    await user.clear(screen.getByRole('textbox', { name: 'Notiz' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Updated')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(writes(spy)).toHaveLength(1))
    expect(await writes(spy)[0]!.clone().json()).toEqual({ WEG_ID: 7, DATUM: '2024-05-17', NOTIZ: 'Updated' })
    await waitFor(() => expect(screen.queryByRole('textbox', { name: 'Notiz' })).not.toBeInTheDocument())
  })

  it('moves selected day context with an edited date while retaining filters', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024/05/17?all=1&beg=501')
    const dialog = await screen.findByRole('dialog')
    await user.click(await within(dialog).findByRole('button', { name: 'Bearbeiten' }))
    fireEvent.change(screen.getByLabelText('Datum'), { target: { value: '2024-05-18' } })
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen/2024/05/18?all=1&beg=501'))
  })

  it('requires deletion confirmation and replaces stale selection with the surviving day', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024/05/17?all=1&beg=501')
    const dialog = await screen.findByRole('dialog')
    await user.click(await within(dialog).findByRole('button', { name: 'Löschen' }))
    expect(writes(spy)).toHaveLength(0)
    await user.click(screen.getByRole('button', { name: 'Löschen bestätigen' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen/2024/05/17?all=1'))
    expect(writes(spy)[0]!.method).toBe('DELETE')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('keeps failed writes recoverable and protects ascent drafts during close', async () => {
    const spy = api({ fail: true })
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024/05/17?beg=501')
    const dialog = await screen.findByRole('dialog')
    await user.click(await within(dialog).findByRole('button', { name: 'Bearbeiten' }))
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), ' Draft')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Write refused')
    await user.click(within(screen.getByLabelText('Datum').closest('aside')!).getByRole('button', { name: /Schließen/ }))
    await user.click(await screen.findByRole('button', { name: 'Weiter bearbeiten' }))
    expect(screen.getByRole('textbox', { name: 'Notiz' })).toHaveValue('Schönes Wetter Draft')
    expect(currentUrl(history)).toContain('beg=501')
    expect(writes(spy)).toHaveLength(1)
  })
})
