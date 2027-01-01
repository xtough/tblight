import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BegehungDetail } from '../api/types.ts'
import * as fx from '../test/fixtures.ts'
import { requestUrl } from '../test/render.tsx'
import { AscentEditor } from './AscentEditor.tsx'

afterEach(() => vi.unstubAllGlobals())

function setup(initial?: BegehungDetail, fail = false, date = '2025-01-01') {
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    const url = requestUrl(input)
    if (request.method !== 'GET') return new Response(JSON.stringify(fail ? { detail: 'Invalid team' } : { ...fx.begehungDetail, ID: initial?.ID ?? 601 }), { status: fail ? 422 : 200 })
    const data = url.pathname === '/api/wege' ? fx.page(fx.wegList)
      : url.pathname === '/api/wege/7' ? fx.wegDetail : url.pathname === '/api/personen' ? fx.personen
        : url.pathname === '/api/begart' ? [{ ID: 0, ART: 'Teilnahme', V: 'F' }, { ID: 1, ART: 'Vorstieg', V: 'T' }, { ID: 2, ART: 'Nachstieg', V: 'F' }]
          : url.pathname === '/api/begstil' ? [{ ID: 1, STIL: 'af', BEWERTUNG: 1 }, { ID: 2, STIL: 'af (o.U.)', BEWERTUNG: 2 }, { ID: 3, STIL: 'RP', BEWERTUNG: 3 }]
            : [...fx.grades, { GRDX: 6, GRDR: 'V' }]
    return new Response(JSON.stringify(data), { status: 200 })
  })
  vi.stubGlobal('fetch', fetchSpy)
  const saved = vi.fn<(record: BegehungDetail) => void>()
  const cancel = vi.fn<() => void>()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><AscentEditor initial={initial} routeId={7} date={date} ownerId={83} onCancel={cancel} onSaved={saved} /></QueryClientProvider>)
  return { fetchSpy, saved, cancel }
}

describe('shared ascent editor', () => {
  it('retains collapsed participant notes through keyboard reorder and save', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup(fx.begehungDetail)
    const member = screen.getAllByRole('group', { name: 'Seilschaftsmitglied' })[1]!
    const section = within(member).getByRole('button', { name: 'Notiz und manueller Grad' })
    await user.click(section)
    await user.type(within(member).getByRole('textbox', { name: 'Notiz zum Seilschaftsmitglied' }), 'Retained')
    await user.click(section)
    await user.click(screen.getByRole('button', { name: 'Erika Berg verschieben' }))
    await user.keyboard('{Enter}{ArrowUp}{Enter}')
    await screen.findByText('Reihenfolge im Entwurf geändert; wird erst beim Speichern übernommen.')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    const payload = await write.json() as { seilschaft: { PERSON_ID: number; NOTIZ: string | null }[] }
    expect(payload.seilschaft[0]).toMatchObject({ PERSON_ID: 5, NOTIZ: 'Retained' })
  })

  it('reorders stable-key participant drafts only until save, preserving stored values', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup(fx.begehungDetail)
    await user.click(await screen.findByRole('button', { name: 'Erika Berg verschieben' }))
    await user.keyboard('{Enter}{ArrowUp}{Enter}')
    await screen.findByText('Reihenfolge im Entwurf geändert; wird erst beim Speichern übernommen.')
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'PUT')).toHaveLength(0)
    expect(screen.getAllByRole('combobox', { name: 'Person' }).map((input) => (input as HTMLSelectElement).value)).toEqual(['5', '83'])
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    const payload = await write.json() as { seilschaft: { PERSON_ID: number; GRDXBEG: number | null }[] }
    expect(payload.seilschaft.map((row) => [row.PERSON_ID, row.GRDXBEG])).toEqual([[5, null], [83, 5]])
  })
  it('prefills route/date/owner and logs numbering, notes, style and attempts with automatic grade', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup()
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    await user.click(screen.getByRole('button', { name: 'Notiz und manueller Grad' }))
    expect(screen.getByRole('combobox', { name: 'Weg' })).toHaveValue('7')
    expect(screen.getByLabelText('Datum')).toHaveValue('2025-01-01')
    const member = screen.getByRole('group', { name: 'Seilschaftsmitglied' })
    expect(within(member).getByRole('combobox', { name: 'Person' })).toHaveValue('83')
    await screen.findByRole('option', { name: 'RP' })
    await user.selectOptions(within(member).getByRole('combobox', { name: 'Stil' }), '3')
    expect(await screen.findByText('Automatischer Grad: VI')).toBeInTheDocument()
    await user.click(within(member).getByRole('checkbox', { name: 'Versuch' }))
    await user.type(within(member).getByRole('textbox', { name: 'Notiz zum Seilschaftsmitglied' }), 'Team note')
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Day note')
    await user.type(screen.getByRole('spinbutton'), '17')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'POST')![0] as Request
    expect(await write.json()).toEqual({ WEG_ID: 7, DATUM: '2025-01-01', GEZ: 17, NOTIZ: 'Day note',
      seilschaft: [{ PERSON_ID: 83, ART: 1, STIL: 3, VERSUCH: 'T', NOTIZ: 'Team note' }] })
  })

  it('preserves the unchanged existing team and stored grades during a note edit', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup(fx.begehungDetail)
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    for (const button of screen.getAllByRole('button', { name: 'Notiz und manueller Grad' })) await user.click(button)
    expect(screen.getAllByRole('checkbox', { name: 'Gespeicherten/manuellen Grad verwenden' }).every((input) => (input as HTMLInputElement).checked)).toBe(true)
    await user.clear(screen.getByRole('textbox', { name: 'Notiz' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Changed')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    expect(await write.json()).toEqual({ WEG_ID: 7, DATUM: '2024-05-17', NOTIZ: 'Changed' })
  })

  it('retains manual grades on style changes unless automatic grading is explicitly selected', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved } = setup(fx.begehungDetail)
    const member = screen.getAllByRole('group', { name: 'Seilschaftsmitglied' })[0]!
    await user.click(within(member).getByRole('button', { name: 'Notiz und manueller Grad' }))
    await screen.findAllByRole('option', { name: 'RP' })
    await user.selectOptions(within(member).getByRole('combobox', { name: 'Stil' }), '3')
    expect(within(member).getByRole('combobox', { name: 'Grad' })).toHaveValue('5')
    await user.click(within(member).getByRole('checkbox', { name: 'Gespeicherten/manuellen Grad verwenden' }))
    expect(await within(member).findByText('Automatischer Grad: VI')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(saved).toHaveBeenCalledOnce())
    const write = fetchSpy.mock.calls.find(([input]) => (input as Request).method === 'PUT')![0] as Request
    const payload = await write.json() as { seilschaft: { GRDXBEG?: number | null }[] }
    expect(payload.seilschaft[0]).not.toHaveProperty('GRDXBEG')
    expect(payload.seilschaft[1]).toHaveProperty('GRDXBEG', null)
  })

  it('uses stable participant keys when adding and removing rows', async () => {
    const user = userEvent.setup()
    setup()
    await user.click(screen.getByRole('button', { name: '+ Seilschaftsmitglied' }))
    await user.click(screen.getByRole('button', { name: '+ Seilschaftsmitglied' }))
    const rows = screen.getAllByRole('group', { name: 'Seilschaftsmitglied' })
    for (const row of rows) await user.click(within(row).getByRole('button', { name: 'Notiz und manueller Grad' }))
    await user.type(within(rows[1]!).getByRole('textbox', { name: 'Notiz zum Seilschaftsmitglied' }), 'First added')
    await user.type(within(rows[2]!).getByRole('textbox', { name: 'Notiz zum Seilschaftsmitglied' }), 'Second added')
    await user.click(within(rows[1]!).getByRole('button', { name: 'Seilschaftsmitglied entfernen' }))
    expect(screen.getAllByRole('textbox', { name: 'Notiz zum Seilschaftsmitglied' }).map((input) => (input as HTMLTextAreaElement).value)).toEqual(['', 'Second added'])
  })

  it('keeps failed drafts and never writes during cancellation', async () => {
    const user = userEvent.setup()
    const { fetchSpy, saved, cancel } = setup(undefined, true)
    await user.click(screen.getByRole('button', { name: 'Notiz und historische Nummerierung' }))
    await user.type(screen.getByRole('textbox', { name: 'Notiz' }), 'Draft')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid team')
    expect(screen.getByRole('textbox', { name: 'Notiz' })).toHaveValue('Draft')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(cancel).toHaveBeenCalledOnce()
    expect(saved).not.toHaveBeenCalled()
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'POST')).toHaveLength(1)
  })

  it('rejects invalid dates and never invents an exact date for historical records', async () => {
    const { fetchSpy } = setup(undefined, false, '2025-02-30')
    fireEvent.submit(screen.getByLabelText('Datum').closest('form')!)
    expect(await screen.findByRole('alert')).toHaveTextContent('Ungültiges Datum')
    expect(fetchSpy.mock.calls.filter(([input]) => (input as Request).method === 'POST')).toHaveLength(0)
  })

  it('locks uncertain exact dates while leaving other metadata editable', () => {
    setup({ ...fx.begehungDetail, DU: 'T', DU_TEXT: 'Sommer 2024' })
    expect(screen.getByLabelText('Datum')).toHaveAttribute('readonly')
    expect(screen.getByText('Sommer 2024')).toBeInTheDocument()
  })
})
