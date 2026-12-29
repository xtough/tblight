import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Person, PersonDetail } from '../api/types.ts'
import * as fx from '../test/fixtures.ts'
import { currentUrl, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

interface StatefulPersonenMockOptions {
  withOwner?: boolean
  initialPersonen?: Person[]
  initialDetails?: Record<number, PersonDetail>
  seilschaftCounts?: Record<number, number>
  nutzerError?: { status: number; detail: string }
}

function jsonResponse(payload: unknown, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function setupPersonenApi(opts: StatefulPersonenMockOptions = {}) {
  const { withOwner = true, seilschaftCounts = { 5: 12 }, nutzerError } = opts
  let owner: { ID: number; NAME: string | null; VORNAME: string | null; SPITZNAME: string | null } | null = withOwner
    ? { ...fx.owner.owner! }
    : null
  let list: Person[] = (opts.initialPersonen ?? fx.personen).map((p) => ({
    ...p,
    IS_OWNER: owner !== null && p.ID === owner.ID,
    IS_NUTZER: owner !== null && p.ID === owner.ID ? true : withOwner ? p.IS_NUTZER : false,
  }))
  const details: Record<number, PersonDetail> = {
    5: { ...fx.personDetail, summary: { ...fx.personDetail.summary }, begehungen: [...fx.personDetail.begehungen] },
    83: {
      ID: 83,
      NAME: 'Muster',
      VORNAME: 'Max',
      SPITZNAME: null,
      GEB: '1977-04-05',
      GEST: null,
      NOTIZ: null,
      PRIOR: null,
      IS_OWNER: withOwner,
      IS_SEILPARTNER: false,
      IS_NUTZER: withOwner,
      summary: {
        N_BEGEHUNGEN: 2987,
        N_LEAD: 2000,
        N_FOLLOW: 987,
        N_ATTEMPTS: 10,
        ERSTE: '1993-05-01',
        LETZTE: '2026-09-19',
        MAX_GRDX: 9,
        MAX_GRAD_TEXT: 'VIIb',
        top_areas: [{ GEBIET_ID: 12, GEBIET: 'Schrammsteine', N_BEGEHUNGEN: 600 }],
      },
      begehungen: [...fx.personDetail.begehungen],
    },
    99: {
      ID: 99,
      NAME: 'Kletter',
      VORNAME: 'Anton',
      SPITZNAME: null,
      GEB: null,
      GEST: null,
      NOTIZ: null,
      PRIOR: null,
      IS_OWNER: false,
      IS_SEILPARTNER: false,
      IS_NUTZER: false,
      summary: {
        N_BEGEHUNGEN: 0,
        N_LEAD: 0,
        N_FOLLOW: 0,
        N_ATTEMPTS: 0,
        ERSTE: null,
        LETZTE: null,
        MAX_GRDX: null,
        MAX_GRAD_TEXT: null,
        top_areas: [],
      },
      begehungen: [],
    },
    ...opts.initialDetails,
  }

  let nextId = 200
  const calls: { method: string; path: string; search: string; body?: unknown }[] = []

  const fetchSpy = vi.fn<typeof fetch>(async (input, init) => {
    const req = input instanceof Request ? input : null
    const method = (req?.method ?? init?.method ?? 'GET').toUpperCase()
    const rawUrl = req ? req.url : String(input)
    const url = new URL(rawUrl, 'http://localhost')
    const path = url.pathname.replace(/^\/api/, '')

    let body: unknown = undefined
    if (method === 'POST' || method === 'PUT') {
      const text = req ? await req.clone().text() : typeof init?.body === 'string' ? init.body : ''
      if (text) body = JSON.parse(text)
    }
    calls.push({ method, path, search: url.search, body })

    if (path === '/owner') return jsonResponse({ owner })
    if (path === '/nutzer' && method === 'POST') {
      if (nutzerError) return jsonResponse({ detail: nutzerError.detail }, nutzerError.status)
      if (owner !== null) return jsonResponse({ detail: 'A logbook owner (NUTZER) already exists.' }, 409)
      const payload = body as { PERSON: number }
      const target = details[payload.PERSON]
      if (!target) return jsonResponse({ detail: `Person ${payload.PERSON} not found` }, 404)
      owner = { ID: target.ID, NAME: target.NAME, VORNAME: target.VORNAME, SPITZNAME: target.SPITZNAME }
      details[target.ID] = { ...target, IS_OWNER: true, IS_NUTZER: true }
      list = list.map((p) => (p.ID === target.ID ? { ...p, IS_OWNER: true, IS_NUTZER: true } : p))
      return jsonResponse(
        {
          ID: 1,
          PERSON: target.ID,
          NAME: target.NAME,
          VORNAME: target.VORNAME,
          SPITZNAME: target.SPITZNAME,
          IS_OWNER: true,
        },
        201,
      )
    }
    if (path === '/begehungen/501') return jsonResponse(fx.begehungDetail)
    if (path === '/personen' && method === 'GET') return jsonResponse(list)

    if (path === '/personen' && method === 'POST') {
      const payload = body as Record<string, unknown>
      const id = nextId++
      const created: PersonDetail = {
        ID: id,
        NAME: (payload.NAME as string | null) ?? null,
        VORNAME: (payload.VORNAME as string | null) ?? null,
        SPITZNAME: (payload.SPITZNAME as string | null) ?? null,
        GEB: (payload.GEB as string | null) ?? null,
        GEST: (payload.GEST as string | null) ?? null,
        NOTIZ: (payload.NOTIZ as string | null) ?? null,
        PRIOR: (payload.PRIOR as number | null) ?? null,
        IS_OWNER: false,
        IS_SEILPARTNER: false,
        IS_NUTZER: false,
        summary: {
          N_BEGEHUNGEN: 0,
          N_LEAD: 0,
          N_FOLLOW: 0,
          N_ATTEMPTS: 0,
          ERSTE: null,
          LETZTE: null,
          MAX_GRDX: null,
          MAX_GRAD_TEXT: null,
          top_areas: [],
        },
        begehungen: [],
      }
      details[id] = created
      list = [
        ...list,
        {
          ID: id,
          NAME: created.NAME,
          VORNAME: created.VORNAME,
          SPITZNAME: created.SPITZNAME,
          N_BEGEHUNGEN: 0,
          LAST_DATUM: null,
          IS_OWNER: false,
          IS_SEILPARTNER: false,
          IS_NUTZER: false,
        },
      ]
      return jsonResponse(created, 201)
    }

    const detailMatch = /^\/personen\/(\d+)$/.exec(path)
    if (detailMatch) {
      const id = Number(detailMatch[1])
      if (method === 'GET') return jsonResponse(details[id] ?? {})
      if (method === 'PUT') {
        const existing = details[id]
        if (!existing) return jsonResponse({ detail: 'Not found' }, 404)
        const payload = body as Record<string, unknown>
        const updated: PersonDetail = {
          ...existing,
          NAME: (payload.NAME as string | null) ?? null,
          VORNAME: (payload.VORNAME as string | null) ?? null,
          SPITZNAME: (payload.SPITZNAME as string | null) ?? null,
          GEB: (payload.GEB as string | null) ?? null,
          GEST: (payload.GEST as string | null) ?? null,
          NOTIZ: (payload.NOTIZ as string | null) ?? null,
          PRIOR: (payload.PRIOR as number | null) ?? null,
        }
        details[id] = updated
        list = list.map((p) =>
          p.ID === id
            ? { ...p, NAME: updated.NAME, VORNAME: updated.VORNAME, SPITZNAME: updated.SPITZNAME }
            : p,
        )
        return jsonResponse(updated, 200)
      }
      if (method === 'DELETE') {
        const existing = details[id]
        if (!existing) return jsonResponse({ detail: 'Not found' }, 404)
        if (existing.IS_NUTZER) {
          return jsonResponse({ detail: { message: 'Linked to NUTZER', dependents: { NUTZER: 1 } } }, 409)
        }
        const seil = seilschaftCounts[id] ?? 0
        const force = url.searchParams.get('force') === 'true'
        if (seil > 0 && !force) {
          return jsonResponse(
            { detail: { message: 'Has SEILSCHAFT dependents', dependents: { SEILSCHAFT: seil } } },
            409,
          )
        }
        delete details[id]
        list = list.filter((p) => p.ID !== id)
        return jsonResponse({ deleted: seil > 0 ? { SEILSCHAFT: seil, PERSONEN: 1 } : { PERSONEN: 1 } })
      }
    }

    return jsonResponse({ detail: `Unmocked ${method} ${path}` }, 404)
  })

  vi.stubGlobal('fetch', fetchSpy)
  return { calls, fetchSpy }
}

describe('PersonenView', () => {
  it('lists all persons alphabetically by default including zero-ascent persons and supports Seilpartner toggle + search', async () => {
    setupPersonenApi()
    const user = userEvent.setup()
    const { history } = renderApp('/personen')

    const table = await screen.findByRole('table', { name: 'Personen' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((r) => within(r).getAllByRole('cell')[0]?.textContent)).toEqual([
      'Berg, Erika',
      'Kletter, Anton',
      'Muster, MaxIch',
    ])

    // Enable "Nur meine Seilpartner"
    await user.click(screen.getByRole('checkbox', { name: 'Nur meine Seilpartner' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/personen?partners=1'))
    expect(within(screen.getByRole('table', { name: 'Personen' })).getAllByRole('row')).toHaveLength(2)
    expect(screen.getByText('Berg, Erika')).toBeInTheDocument()
    expect(screen.queryByText('Kletter, Anton')).not.toBeInTheDocument()

    // Search by nickname
    await user.type(screen.getByRole('searchbox', { name: 'Suche' }), 'Riki')
    await waitFor(() => expect(currentUrl(history)).toBe('/personen?partners=1&q=Riki'))
    expect(screen.getByText('Berg, Erika')).toBeInTheDocument()
  })

  it('restores filters, sort, and selected person from URL and opens ascent detail with back-button support', async () => {
    setupPersonenApi()
    const user = userEvent.setup()
    const { history } = renderApp('/personen?sort=count&person=5')

    const panel = await screen.findByRole('complementary', { name: 'Erika Berg' })
    expect(within(panel).getByText('Stammseilpartnerin')).toBeInTheDocument()
    expect(within(panel).getByText('1984-03-11')).toBeInTheDocument()
    expect(within(panel).getByText('Schrammsteine (2)')).toBeInTheDocument()

    // Master list sorted by count descending: Max (2987), Erika (400), Anton (0)
    const table = screen.getByRole('table', { name: 'Personen' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows[0]).toHaveTextContent('Muster, Max')
    expect(rows[1]).toHaveTextContent('Berg, Erika')
    expect(rows[2]).toHaveTextContent('Kletter, Anton')

    // Click shared ascent row -> opens BegehungDetailPanel with ?beg=501
    const ascentsTable = within(panel).getByRole('table', { name: 'Gemeinsame Begehungen' })
    await user.click(within(ascentsTable).getByText('2024-05-17'))
    await waitFor(() => expect(currentUrl(history)).toBe('/personen?sort=count&person=5&beg=501'))
    expect(await screen.findByRole('dialog', { name: '2024-05-17' })).toBeInTheDocument()

    // Back closes ascent detail while keeping person 5 selected
    history.back()
    await waitFor(() => expect(currentUrl(history)).toBe('/personen?sort=count&person=5'))
    expect(screen.queryByRole('dialog', { name: '2024-05-17' })).not.toBeInTheDocument()
    expect(screen.getByRole('complementary', { name: 'Erika Berg' })).toBeInTheDocument()
  })

  it('creates a new person, clears conflicting Seilpartner filter, and selects the new person', async () => {
    const { calls } = setupPersonenApi()
    const user = userEvent.setup()
    const { history } = renderApp('/personen?partners=1')

    await screen.findByText('Berg, Erika')
    await user.click(screen.getByRole('button', { name: '+ Person' }))

    const panel = await screen.findByRole('complementary', { name: 'Neue Person' })
    // Validation when empty
    await user.click(within(panel).getByRole('button', { name: 'Speichern' }))
    expect(within(panel).getByRole('alert')).toHaveTextContent('Bitte mindestens Vor- oder Nachname eingeben.')

    await user.type(within(panel).getByLabelText('Vorname'), 'Lena')
    await user.type(within(panel).getByLabelText('Nachname'), 'Weber')
    await user.type(within(panel).getByLabelText('Spitzname'), 'Leni')
    await user.type(within(panel).getByLabelText('Geboren'), '1992-08-14')
    await user.click(within(panel).getByRole('button', { name: 'Speichern' }))

    await waitFor(() => expect(currentUrl(history)).toBe('/personen?person=200'))
    const createdPanel = await screen.findByRole('complementary', { name: 'Lena Weber' })
    expect(within(createdPanel).getByText('1992-08-14')).toBeInTheDocument()
    expect(screen.getByText('Weber, Lena')).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST' && c.path === '/personen')).toBe(true)
  })

  it('edits an existing person inline and updates list and detail pane', async () => {
    setupPersonenApi()
    const user = userEvent.setup()
    renderApp('/personen?person=99')

    const panel = await screen.findByRole('complementary', { name: 'Anton Kletter' })
    expect(within(panel).getByText('Keine gemeinsamen Begehungen vorhanden.')).toBeInTheDocument()

    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    const nickInput = within(panel).getByLabelText('Spitzname')
    await user.type(nickInput, 'Toni')
    await user.click(within(panel).getByRole('button', { name: 'Speichern' }))

    await waitFor(() => expect(within(panel).queryByRole('button', { name: 'Speichern' })).not.toBeInTheDocument())
    expect(within(panel).getAllByText('Toni').length).toBeGreaterThanOrEqual(1)
  })

  it('enforces two-step confirmation for SEILSCHAFT dependents and prevents deleting a NUTZER person', async () => {
    const { calls } = setupPersonenApi({ seilschaftCounts: { 5: 12 } })
    const user = userEvent.setup()
    const { history } = renderApp('/personen?person=83')

    // NUTZER-linked person cannot be deleted
    const ownerPanel = await screen.findByRole('complementary', { name: 'Max Muster' })
    expect(within(ownerPanel).getByRole('button', { name: 'Löschen' })).toBeDisabled()
    expect(within(ownerPanel).getByText('Logbuch-Nutzer können nicht gelöscht werden.')).toBeInTheDocument()

    // Switch to partner (ID=5) with 12 SEILSCHAFT rows -> 409 warning, then force=true on confirm
    await user.click(screen.getByText('Berg, Erika'))
    const partnerPanel = await screen.findByRole('complementary', { name: 'Erika Berg' })
    await user.click(within(partnerPanel).getByRole('button', { name: 'Löschen' }))

    const warning = await within(partnerPanel).findByRole('alert')
    expect(warning).toHaveTextContent('12 Seilschafts-Einträgen')
    expect(calls.some((c) => c.method === 'DELETE' && c.path === '/personen/5' && c.search === '')).toBe(true)
    expect(calls.some((c) => c.method === 'DELETE' && c.search.includes('force=true'))).toBe(false)

    await user.click(within(partnerPanel).getByRole('button', { name: 'Endgültig löschen' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/personen'))
    expect(calls.some((c) => c.method === 'DELETE' && c.path === '/personen/5' && c.search === '?force=true')).toBe(true)
    expect(screen.queryByText('Berg, Erika')).not.toBeInTheDocument()
  })

  it('hides the Seilpartner toggle when no logbook owner can be resolved', async () => {
    setupPersonenApi({ withOwner: false })
    renderApp('/personen', { lang: 'en' })

    await screen.findByRole('table', { name: 'Persons' })
    expect(screen.queryByRole('checkbox', { name: 'Only my rope partners' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: '+ Person' })).toBeInTheDocument()
    expect(screen.getByText(/No logbook owner is configured yet/)).toBeInTheDocument()
  })

  it('promotes an existing person to logbook owner via POST /api/nutzer and refreshes UI', async () => {
    const { calls } = setupPersonenApi({ withOwner: false })
    const user = userEvent.setup()
    renderApp('/personen?person=99', { lang: 'en' })

    const panel = await screen.findByRole('complementary', { name: 'Anton Kletter' })
    expect(screen.getByText(/No logbook owner is configured yet/)).toBeInTheDocument()

    const promoteBtn = within(panel).getByRole('button', { name: 'Set as logbook owner' })
    await user.click(promoteBtn)

    await waitFor(() =>
      expect(calls.some((c) => c.method === 'POST' && c.path === '/nutzer' && JSON.stringify(c.body) === '{"PERSON":99}')).toBe(true),
    )
    await waitFor(() => expect(within(panel).queryByRole('button', { name: 'Set as logbook owner' })).not.toBeInTheDocument())
    expect(within(panel).getByText('Me')).toBeInTheDocument()
    expect(within(panel).getByText('User')).toBeInTheDocument()
    expect(within(panel).getByRole('button', { name: 'Delete' })).toBeDisabled()
    expect(screen.queryByText(/No logbook owner is configured yet/)).not.toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Only my rope partners' })).toBeInTheDocument()
  })

  it('pre-checks Set as logbook owner on an empty DB and chains create + promote', async () => {
    const { calls } = setupPersonenApi({ withOwner: false, initialPersonen: [], initialDetails: {} })
    const user = userEvent.setup()
    const { history } = renderApp('/personen', { lang: 'en' })

    await screen.findByText('No persons found.')
    await user.click(screen.getByRole('button', { name: '+ Person' }))

    const panel = await screen.findByRole('complementary', { name: 'New person' })
    const checkbox = within(panel).getByRole('checkbox', { name: 'Set as logbook owner' })
    expect(checkbox).toBeChecked()

    await user.type(within(panel).getByLabelText('First name'), 'Ada')
    await user.type(within(panel).getByLabelText('Last name'), 'Lovelace')
    await user.click(within(panel).getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(currentUrl(history)).toBe('/personen?person=200'))
    const createdPanel = await screen.findByRole('complementary', { name: 'Ada Lovelace' })
    await waitFor(() => expect(within(createdPanel).getByText('Me')).toBeInTheDocument())
    expect(calls.some((c) => c.method === 'POST' && c.path === '/personen')).toBe(true)
    expect(calls.some((c) => c.method === 'POST' && c.path === '/nutzer' && JSON.stringify(c.body) === '{"PERSON":200}')).toBe(true)
    expect(screen.queryByText(/No logbook owner is configured yet/)).not.toBeInTheDocument()
  })

  it('defaults Set as logbook owner unchecked when persons already exist in an ownerless DB', async () => {
    const { calls } = setupPersonenApi({ withOwner: false })
    const user = userEvent.setup()
    renderApp('/personen', { lang: 'en' })

    await screen.findByRole('table', { name: 'Persons' })
    await user.click(screen.getByRole('button', { name: '+ Person' }))

    const panel = await screen.findByRole('complementary', { name: 'New person' })
    const checkbox = within(panel).getByRole('checkbox', { name: 'Set as logbook owner' })
    expect(checkbox).not.toBeChecked()

    await user.type(within(panel).getByLabelText('First name'), 'Grace')
    await user.type(within(panel).getByLabelText('Last name'), 'Hopper')
    await user.click(within(panel).getByRole('button', { name: 'Save' }))

    await screen.findByRole('complementary', { name: 'Grace Hopper' })
    expect(calls.some((c) => c.method === 'POST' && c.path === '/personen')).toBe(true)
    expect(calls.some((c) => c.method === 'POST' && c.path === '/nutzer')).toBe(false)
  })

  it('surfaces promotion errors clearly while keeping a newly created person saved', async () => {
    setupPersonenApi({
      withOwner: false,
      initialPersonen: [],
      initialDetails: {},
      nutzerError: { status: 409, detail: 'A logbook owner (NUTZER) already exists.' },
    })
    const user = userEvent.setup()
    renderApp('/personen', { lang: 'en' })

    await screen.findByText('No persons found.')
    await user.click(screen.getByRole('button', { name: '+ Person' }))

    const panel = await screen.findByRole('complementary', { name: 'New person' })
    await user.type(within(panel).getByLabelText('First name'), 'Ada')
    await user.type(within(panel).getByLabelText('Last name'), 'Lovelace')
    await user.click(within(panel).getByRole('button', { name: 'Save' }))

    const createdPanel = await screen.findByRole('complementary', { name: 'Ada Lovelace' })
    expect(within(createdPanel).getByRole('alert')).toHaveTextContent(
      'Logbook owner could not be set (A logbook owner (NUTZER) already exists.).',
    )
    expect(screen.getByText('Lovelace, Ada')).toBeInTheDocument()
  })
})
