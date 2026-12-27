import { act, render, screen, waitFor, within } from '@testing-library/react'
import { createBrowserHistory } from '@tanstack/react-router'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp, requestUrl, testQueryClient } from '../test/render.tsx'
import { App } from '../App.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function api(overrides: Parameters<typeof mockApi>[0] = {}) {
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
    '/grade_lookup': fx.grades,
    '/wege': (url: URL) => {
      const pageNo = Number(url.searchParams.get('page') ?? 1)
      return fx.page(fx.wegList, pageNo, 160)
    },
    '/wege/tree': fx.wegTree,
    '/wege/7': fx.wegDetail,
    ...overrides,
  })
}

const wegeRequests = (spy: ReturnType<typeof api>) =>
  spy
    .mock.calls.map(([input]) => requestUrl(input))
    .filter((u) => u.pathname === '/api/wege')

const treeRequests = (spy: ReturnType<typeof api>) =>
  spy
    .mock.calls.map(([input]) => requestUrl(input))
    .filter((u) => u.pathname === '/api/wege/tree')

async function choose(user: ReturnType<typeof userEvent.setup>, field: RegExp, option: string) {
  const control = screen.getAllByRole('button', { name: field }).find((button) => button.getAttribute('aria-haspopup') === 'listbox')
  expect(control).toBeDefined()
  await user.click(control!)
  await user.click(await screen.findByRole('option', { name: option }))
}

async function expandTreeRow(user: ReturnType<typeof userEvent.setup>, tree: HTMLElement, label: string) {
  const row = within(tree).getByText(label).closest('[role="row"]') as HTMLElement
  await user.click(within(row).getAllByRole('button').find((button) => button.getAttribute('slot') === 'chevron')!)
}

describe('Wege view', () => {
  it('keeps unsaved edits on cancelled navigation and discards only after confirmation', async () => {
    const spy = api({ '/begehungen/tree': { level: 'year', items: [] }, '/q': [], '/status': [], '/gipfeltypen': [], '/gipfelgruppen': [] })
    const user = userEvent.setup()
    const { history } = renderApp('/wege?sel=gipfel%3A88')
    const panel = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.clear(within(panel).getByRole('textbox', { name: 'Name' }))
    await user.type(within(panel).getByRole('textbox', { name: 'Name' }), 'Unsaved summit')
    await user.click(screen.getByRole('link', { name: 'Begehungen' }))
    const warning = await screen.findByRole('dialog', { name: 'Ungespeicherte Änderungen verwerfen?' })
    await user.click(within(warning).getByRole('button', { name: 'Weiter bearbeiten' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(currentUrl(history)).toBe('/wege?sel=gipfel%3A88')
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Unsaved summit')
    await user.click(screen.getByRole('link', { name: 'Begehungen' }))
    await user.click(await screen.findByRole('button', { name: 'Änderungen verwerfen' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen'))
    expect(spy.mock.calls.filter(([input]) => input instanceof Request && input.method === 'PUT')).toHaveLength(0)
  })

  it('protects dirty edits from pane closing and replacing them with root creation', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?sel=region%3A1&q=keep')
    const panel = await screen.findByRole('complementary', { name: 'Sächsische Schweiz' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.clear(within(panel).getByRole('textbox', { name: 'Name' }))
    await user.type(within(panel).getByRole('textbox', { name: 'Name' }), 'Draft')
    await user.click(within(panel).getByRole('button', { name: 'Schließen' }))
    await user.click(await screen.findByRole('button', { name: 'Weiter bearbeiten' }))
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft')
    await user.click(screen.getByRole('button', { name: '+ Land' }))
    await user.click(await screen.findByRole('button', { name: 'Änderungen verwerfen' }))
    await screen.findByRole('complementary', { name: 'Land anlegen' })
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('')
    expect(currentUrl(history)).toContain('sel=region%3A1')
  })

  it('blocks browser Back for unsaved route edits without changing history until confirmed', async () => {
    api({ '/gipfel': fx.page(fx.gipfelList) })
    const user = userEvent.setup()
    const previous = { url: window.location.href, state: window.history.state as unknown }
    window.history.replaceState(null, '', '/wege?sel=gipfel%3A88')
    const history = createBrowserHistory()
    const mounted = render(<App queryClient={testQueryClient()} history={history} lang="de" />)
    try {
      const summit = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
      await user.click(within(summit).getByText('Alter Weg'))
      const route = await screen.findByRole('complementary', { name: 'Alter Weg' })
      history.flush()
      await user.click(within(route).getByRole('button', { name: 'Bearbeiten' }))
      await user.clear(within(route).getByRole('textbox', { name: 'Name' }))
      await user.type(within(route).getByRole('textbox', { name: 'Name' }), 'Draft route')
      act(() => history.back())
      await user.click(await screen.findByRole('button', { name: 'Weiter bearbeiten' }))
      await waitFor(() => expect(window.location.search).toBe('?sel=weg%3A7'))
      expect(currentUrl(history)).toBe('/wege?sel=weg%3A7')
      expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft route')
      const unload = new Event('beforeunload', { cancelable: true })
      window.dispatchEvent(unload)
      expect(unload.defaultPrevented).toBe(true)
      act(() => history.back())
      await user.click(await screen.findByRole('button', { name: 'Änderungen verwerfen' }))
      await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
      expect(currentUrl(history)).toBe('/wege?sel=gipfel%3A88')
      act(() => history.forward())
      await screen.findByRole('complementary', { name: 'Alter Weg' })
      expect(screen.queryByRole('textbox', { name: 'Name' })).not.toBeInTheDocument()
      const cleanUnload = new Event('beforeunload', { cancelable: true })
      window.dispatchEvent(cleanUnload)
      expect(cleanUnload.defaultPrevented).toBe(false)
    } finally {
      mounted.unmount()
      history.destroy()
      window.history.replaceState(previous.state, '', previous.url)
    }
  })

  it('does not lose a summit draft when its read query fails during refetch', async () => {
    let fail = false
    const spy = api({ '/q': [], '/status': [], '/gipfeltypen': [], '/gipfelgruppen': [] })
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => fail && requestUrl(input).pathname === '/api/gipfel/88'
      ? new Response(JSON.stringify({ detail: 'Refetch failed' }), { status: 503 }) : original(input, init))
    const user = userEvent.setup()
    const { queryClient } = renderApp('/wege?sel=gipfel%3A88')
    const panel = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.clear(within(panel).getByRole('textbox', { name: 'Name' }))
    await user.type(within(panel).getByRole('textbox', { name: 'Name' }), 'Draft')
    fail = true
    await act(async () => { await queryClient.invalidateQueries({ queryKey: ['gipfel', 'detail', 88] }) })
    expect(screen.getByRole('textbox', { name: 'Name' })).toHaveValue('Draft')
    await user.click(within(panel).getByRole('button', { name: 'Schließen' }))
    expect(await screen.findByRole('dialog', { name: 'Ungespeicherte Änderungen verwerfen?' })).toBeInTheDocument()
  })

  it('prevents discarding during save and cancels stale navigation after a successful write', async () => {
    let finish: ((response: Response) => void) | undefined
    const spy = api()
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => input instanceof Request && input.method === 'PUT'
      ? new Promise<Response>((resolve) => { finish = resolve }) : original(input, init))
    const user = userEvent.setup()
    const { history } = renderApp('/wege?sel=region%3A1')
    const panel = await screen.findByRole('complementary', { name: 'Sächsische Schweiz' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.clear(within(panel).getByRole('textbox', { name: 'Name' }))
    await user.type(within(panel).getByRole('textbox', { name: 'Name' }), 'Saved region')
    await user.click(within(panel).getByRole('button', { name: 'Speichern' }))
    await user.click(screen.getByRole('link', { name: 'Begehungen' }))
    const warning = await screen.findByRole('dialog', { name: 'Ungespeicherte Änderungen verwerfen?' })
    expect(within(warning).getByRole('button', { name: 'Änderungen verwerfen' })).toBeDisabled()
    await act(async () => { finish?.(new Response(JSON.stringify({ ...fx.regionDetail, REGION: 'Saved region' }), { status: 200 })) })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(currentUrl(history)).toBe('/wege?sel=region%3A1')
  })

  it.each([
    { selection: 'land:34', name: 'Deutschland', parent: undefined },
    { selection: 'region:1', name: 'Sächsische Schweiz', parent: 'land:34' },
    { selection: 'gebiet:12', name: 'Schrammsteine', parent: 'region:1' },
    { selection: 'gruppe:40', name: 'Gruppe am Falkenstein', parent: 'gebiet:12' },
    { selection: 'gipfel:88', name: 'Schrammtorwächter', parent: 'gebiet:12' },
    { selection: 'weg:7', name: 'Alter Weg', parent: 'gipfel:88' },
  ])('confirms deletion of $selection twice and selects its surviving context', async ({ selection, name, parent }) => {
    const spy = api()
    const original = spy.getMockImplementation()!
    const calls: boolean[] = []
    spy.mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === 'DELETE') {
        const forced = requestUrl(input).searchParams.get('force') === 'true'
        calls.push(forced)
        return new Response(JSON.stringify(forced ? { deleted: { WEGE: 2 } } : { detail: { dependents: { WEGE: 2 } } }), { status: forced ? 200 : 409 })
      }
      return original(input, init)
    })
    const user = userEvent.setup()
    const { history } = renderApp(`/wege?q=keep&mine=1&sel=${encodeURIComponent(selection)}`)
    const panel = await screen.findByRole('complementary', { name })
    await user.click(within(panel).getByRole('button', { name: 'Löschen' }))
    expect(calls).toEqual([])
    await user.click(await screen.findByRole('button', { name: 'Löschen bestätigen' }))
    await screen.findByRole('button', { name: 'Abhängige Daten mitlöschen' })
    expect(calls).toEqual([false])
    await user.click(screen.getByRole('button', { name: 'Abhängige Daten mitlöschen' }))
    await waitFor(() => expect(new URL(currentUrl(history), 'http://localhost').searchParams.get('sel')).toBe(parent ?? null))
    expect(calls).toEqual([false, true])
    expect(new URL(currentUrl(history), 'http://localhost').searchParams.get('q')).toBe('keep')
    expect(new URL(currentUrl(history), 'http://localhost').searchParams.get('mine')).toBe('1')
  })

  it('edits a route inline without resubmitting read-only or unresolved attributes', async () => {
    let data = fx.wegDetail
    const spy = api({ '/wege/7': () => data, '/gipfel': fx.page(fx.gipfelList), '/wegetypen': [],
      '/q': [], '/si': [], '/grdsprung': [], '/ausrichtung': [], '/status': [], '/wertungheini': [], '/wertungkkf': [],
      '/a': [], '/c': [], '/e': [], '/info': [], '/lage': [], '/n': [], '/s': [] })
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === 'PUT' && requestUrl(input).pathname === '/api/wege/7') {
        const payload = await input.clone().json() as { WEG: string }
        data = { ...data, WEG: payload.WEG }
        return new Response(JSON.stringify(data), { status: 200 })
      }
      return original(input, init)
    })
    const user = userEvent.setup()
    const { history } = renderApp('/wege?sel=weg%3A7')
    const panel = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.clear(within(panel).getByRole('textbox', { name: 'Name' }))
    await user.type(within(panel).getByRole('textbox', { name: 'Name' }), 'Renamed route')
    await user.click(within(panel).getByRole('button', { name: 'Speichern' }))
    await screen.findByRole('complementary', { name: 'Renamed route' })
    expect(currentUrl(history)).toBe('/wege?sel=weg%3A7')
    const request = spy.mock.calls.find(([input]) => input instanceof Request && input.method === 'PUT')![0] as Request
    expect(await request.json()).toEqual({ WEG: 'Renamed route', GIPFEL_ID: 88 })
  })

  it('edits a region inline and clears only incompatible country scope after a move', async () => {
    let moved = false
    const updated = { ...fx.regionDetail, LAND_ID: 33, LAND: 'Tschechische Republik' }
    const spy = api({ '/regionen/1': () => moved ? updated : fx.regionDetail })
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === 'PUT' && requestUrl(input).pathname === '/api/regionen/1') {
        moved = true
        return new Response(JSON.stringify(updated), { status: 200 })
      }
      return original(input, init)
    })
    const user = userEvent.setup()
    const { history } = renderApp('/wege?land=34&region=1&q=keep&mine=1&sel=region%3A1')
    const panel = await screen.findByRole('complementary', { name: 'Sächsische Schweiz' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.selectOptions(within(panel).getByRole('combobox', { name: 'Land' }), '33')
    await user.click(within(panel).getByRole('button', { name: 'Speichern' }))
    await waitFor(() => expect(new URL(currentUrl(history), 'http://localhost').searchParams.has('land')).toBe(false))
    const params = new URL(currentUrl(history), 'http://localhost').searchParams
    expect(params.get('region')).toBe('1')
    expect(params.get('q')).toBe('keep')
    expect(params.get('mine')).toBe('1')
    expect(params.get('sel')).toBe('region:1')
    expect(screen.getByRole('navigation', { name: 'Hierarchiepfad' })).toHaveTextContent('Tschechische Republik')
  })

  it.each([
    { selection: 'land:34', action: '+ Region', parent: 34 },
    { selection: 'region:1', action: '+ Gebiet', parent: 1 },
    { selection: 'gebiet:12', action: '+ Gipfelgruppe', parent: 12 },
    { selection: 'gebiet:12', action: '+ Gipfel', parent: 12 },
    { selection: 'gruppe:40', action: '+ Gipfel', parent: 12 },
    { selection: 'gipfel:88', action: '+ Weg', parent: 88 },
  ])('prefills parent context for $action from $selection', async ({ selection, action, parent }) => {
    const spy = api()
    const user = userEvent.setup()
    renderApp(`/wege?sel=${encodeURIComponent(selection)}`)
    await user.click(await screen.findByRole('button', { name: action }))
    expect(screen.getByRole('textbox', { name: /^Übergeordnet/ })).toHaveValue(String(parent))
    expect(screen.queryByRole('textbox', { name: 'Gipfelgruppe' })?.getAttribute('value')).toBe(selection === 'gruppe:40' ? '40' : undefined)
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(spy.mock.calls.filter(([input]) => input instanceof Request && input.method === 'POST')).toHaveLength(0)
  })

  it('creates a country from root and selects its empty detail and tree node', async () => {
    let created = false
    const country = { ...fx.landDetail, ID: 501, LAND: 'New country', NKZ: 'NL', N_REGIONEN: 0, N_WEGE: 0, regionen: [] }
    const spy = api({
      '/laender/501': country,
      '/wege/tree': (url: URL) => {
        const branch = fx.wegTree(url)
        return created && branch.level === 'land' ? { ...branch, items: [...branch.items, { ID: 501, LAND: 'New country', N_WEGE: 0 }] } : branch
      },
    })
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === 'POST' && requestUrl(input).pathname === '/api/laender') {
        created = true
        return new Response(JSON.stringify(country), { status: 201 })
      }
      return original(input, init)
    })
    const user = userEvent.setup()
    const { history } = renderApp('/wege')
    await user.click(await screen.findByRole('button', { name: '+ Land' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'New country')
    await user.type(screen.getByRole('textbox', { name: 'Länderkennzeichen' }), 'NL')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await screen.findByRole('complementary', { name: 'New country' })
    expect(currentUrl(history)).toBe('/wege?sel=land%3A501')
    const tree = screen.getByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(await within(tree).findByText('New country')).toBeInTheDocument()
  })

  it('selects a created route excluded by owner filtering without changing filters', async () => {
    const route = { ...fx.wegDetail, ID: 501, WEG: 'New route', GRDX: null, GRAD_TEXT: null, begehungen: [] }
    const spy = api({ '/wege/501': route })
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => input instanceof Request && input.method === 'POST' && requestUrl(input).pathname === '/api/wege'
      ? new Response(JSON.stringify(route), { status: 201 }) : original(input, init))
    const user = userEvent.setup()
    const { history } = renderApp('/wege?mine=1&sel=gipfel%3A88')
    await user.click(await screen.findByRole('button', { name: '+ Weg' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'New route')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await screen.findByRole('complementary', { name: 'New route' })
    expect(currentUrl(history)).toBe('/wege?mine=1&sel=weg%3A501')
    expect(await screen.findByText(/durch die aktiven Filter ausgeblendet/)).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Nur meine Begehungen' })).toBeChecked()
  })

  it('lazily expands via chevrons and selects any level into the inline master-detail pane', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege')

    const tree = await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(within(tree).getByText('Deutschland')).toBeInTheDocument()
    expect(within(tree).queryByText('Sächsische Schweiz')).toBeNull()

    // Clicking a branch row selects it into the right detail pane without blocking the tree
    await user.click(within(tree).getByText('Deutschland'))
    const landPane = await screen.findByRole('complementary', { name: 'Deutschland' })
    expect(landPane).toHaveTextContent('4.400')
    expect(currentUrl(history)).toBe('/wege?sel=land%3A34')

    // Expanding via chevron keeps selection and lazily loads child levels
    await expandTreeRow(user, tree, 'Deutschland')
    await within(tree).findByText('Sächsische Schweiz')

    await expandTreeRow(user, tree, 'Sächsische Schweiz')
    await within(tree).findByText('Schrammsteine')

    await expandTreeRow(user, tree, 'Schrammsteine')
    await within(tree).findByText('Gruppe am Falkenstein')
    expect(within(tree).getByText('Schrammtorwächter')).toBeInTheDocument()

    // Select a Gipfelgruppe into the detail pane
    await user.click(within(tree).getByText('Gruppe am Falkenstein'))
    const grpPane = await screen.findByRole('complementary', { name: 'Gruppe am Falkenstein' })
    expect(grpPane).toHaveTextContent('Markante Gruppe')
    expect(currentUrl(history)).toBe('/wege?sel=gruppe%3A40')

    // Expand Gipfelgruppe -> Falkenstein -> Turnerweg
    await expandTreeRow(user, tree, 'Gruppe am Falkenstein')
    await within(tree).findByText('Falkenstein')
    await expandTreeRow(user, tree, 'Falkenstein')
    await within(tree).findByText('Turnerweg')
    expect(within(tree).getByText('★★★')).toBeInTheDocument()

    // Expand ungrouped summit -> Alter Weg & Westkante with distinct quality symbols
    await expandTreeRow(user, tree, 'Schrammtorwächter')
    await within(tree).findByText('Alter Weg')
    expect(within(tree).getByText('★★')).toBeInTheDocument()
    expect(within(tree).getByText('~')).toBeInTheDocument()

    // Clicking a route selects it into the inline detail pane
    await user.click(within(tree).getByText('Alter Weg'))
    const wegPane = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await within(wegPane).findByText('Durch den Kamin zum Gipfel.')
    expect(currentUrl(history)).toBe('/wege?sel=weg%3A7')

    expect(treeRequests(spy).map((u) => u.searchParams.get('level'))).toContain('gebiet_children')
    expect(treeRequests(spy).map((u) => u.searchParams.get('level'))).toContain('gruppe_gipfel')
  })

  it('auto-expands filtered geographic ancestors in tree mode', async () => {
    api()
    renderApp('/wege?gebiet=12')
    const tree = await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    await within(tree).findByText('Gruppe am Falkenstein')
    expect(within(tree).getByText('Schrammtorwächter')).toBeInTheDocument()
  })

  it('auto-expands selected node ancestors, renders interactive breadcrumb, and supports Back history', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?sel=weg%3A7')

    const aside = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await within(aside).findByText('Durch den Kamin zum Gipfel.')

    // Ancestors of Weg 7 auto-expanded in the tree
    const tree = await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    await within(tree).findByText('Alter Weg')

    // Breadcrumb reflects the full path (omitting Gipfelgruppe for ungrouped summit)
    const nav = screen.getByRole('navigation', { name: 'Hierarchiepfad' })
    expect(nav).toHaveTextContent('Alle›Deutschland›Sächsische Schweiz›Schrammsteine›Schrammtorwächter›Alter Weg')

    // Clicking an ancestor breadcrumb segment switches selection up to Gebiet
    await user.click(within(nav).getByRole('button', { name: 'Schrammsteine' }))
    await screen.findByRole('complementary', { name: 'Schrammsteine' })
    expect(currentUrl(history)).toBe('/wege?sel=gebiet%3A12')

    // Clicking a child summit inside Gebiet detail drills down, then clicking a route drills down again
    await user.click(within(screen.getByRole('complementary', { name: 'Schrammsteine' })).getByText('Schrammtorwächter'))
    const gipfelPane = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(currentUrl(history)).toBe('/wege?sel=gipfel%3A88')

    await user.click(within(gipfelPane).getByText('Alter Weg'))
    await screen.findByRole('complementary', { name: 'Alter Weg' })
    expect(currentUrl(history)).toBe('/wege?sel=weg%3A7')

    // Browser Back returns to Gipfel
    act(() => history.back())
    await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(currentUrl(history)).toBe('/wege?sel=gipfel%3A88')

    // Clicking root breadcrumb clears geographic scope and selection
    await user.click(within(nav).getByRole('button', { name: 'Alle' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege'))
    expect(screen.queryByRole('complementary')).toBeNull()
  })

  it('filters by Only my ascents in both tree and list views and hides the toggle without an owner', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege')

    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    const toggle = await screen.findByRole('checkbox', { name: 'Nur meine Begehungen' })
    expect(toggle).not.toBeChecked()

    await user.click(toggle)
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?mine=1'))
    await waitFor(() => {
      const lastTree = treeRequests(spy).at(-1)!
      expect(lastTree.searchParams.get('only_mine')).toBe('true')
    })

    // Switching to list preserves mine=1 and passes only_mine=true to /api/wege
    const viewSwitch = screen.getByRole('radiogroup', { name: 'Ansicht' })
    await user.click(within(viewSwitch).getByRole('radio', { name: 'Liste' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?mine=1&view=list'))
    await waitFor(() => {
      const lastWege = wegeRequests(spy).at(-1)!
      expect(lastWege.searchParams.get('only_mine')).toBe('true')
    })
  })

  it('hides Only my ascents toggle when no logbook owner is configured', async () => {
    api({ '/owner': { owner: null } })
    renderApp('/wege')
    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(screen.queryByRole('checkbox', { name: 'Nur meine Begehungen' })).toBeNull()
  })

  it('toggles between Tree and List while preserving filters and URL', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?grdmin=5')
    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })

    const viewSwitch = screen.getByRole('radiogroup', { name: 'Ansicht' })
    expect(within(viewSwitch).getByRole('radio', { name: 'Baum' })).toBeChecked()

    await user.click(within(viewSwitch).getByRole('radio', { name: 'Liste' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?grdmin=5&view=list'))
    await screen.findByRole('grid', { name: 'Wege' })

    await user.click(within(viewSwitch).getByRole('radio', { name: 'Baum' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?grdmin=5'))
    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
  })

  it('cascades Land, Region, and Gebiet filters and passes them to the API', async () => {
    const spy = api({
      '/regionen': [
        ...fx.regionen,
        { ID: 3, REGION: 'Adersbach', NAME2: null, LAND_ID: 33, LAND: 'Tschechische Republik' },
      ],
      '/gebiete': [
        ...fx.gebiete,
        {
          ID: 30,
          GEBIET: 'Felsenstadt',
          NAME2: null,
          REGION_ID: 3,
          REGION: 'Adersbach',
          LAND_ID: 33,
          LAND: 'Tschechische Republik',
          GESTEIN: 'Sandstein',
          NOTIZ: null,
          N_GIPFEL: 20,
          N_WEGE: 100,
        },
      ],
    })
    const user = userEvent.setup()
    const { history } = renderApp('/wege?view=list')
    await screen.findByRole('grid', { name: 'Wege' })

    await choose(user, /Land$/, 'Deutschland')
    await user.click(screen.getByRole('button', { name: /Region$/ }))
    expect(await screen.findByRole('option', { name: 'Sächsische Schweiz' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Adersbach' })).toBeNull()
    await user.click(screen.getByRole('option', { name: 'Sächsische Schweiz' }))

    await user.click(screen.getByRole('button', { name: /Gebiet$/ }))
    expect(await screen.findByRole('option', { name: 'Schrammsteine' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Dahner Felsenland' })).toBeNull()
    await user.click(screen.getByRole('option', { name: 'Schrammsteine' }))

    await user.click(screen.getByRole('button', { name: 'Filtern' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?view=list&land=34&region=1&gebiet=12'))
    await waitFor(() => {
      const last = wegeRequests(spy).at(-1)!
      expect(last.searchParams.get('land_id')).toBe('34')
      expect(last.searchParams.get('region_id')).toBe('1')
      expect(last.searchParams.get('gebiet_id')).toBe('12')
    })
  })

  it('lists routes with country, region, area, grade, quality symbol, tags and ascent count', async () => {
    api()
    renderApp('/wege?view=list')
    const table = await screen.findByRole('grid', { name: 'Wege' })
    const row = within(table).getByText('Alter Weg').closest('tr')!
    expect(row).toHaveTextContent('Deutschland')
    expect(row).toHaveTextContent('Sächsische Schweiz')
    expect(row).toHaveTextContent('Schrammsteine')
    expect(within(row).getByText('IV')).toHaveClass('grade')
    expect(within(row).getByText('★★')).toHaveAttribute('title', '★★ sehr gut')
    expect(within(row).getByText('Kamin')).toHaveClass('tag')
    expect(within(row).getByText('Riss')).toHaveClass('tag')
    expect(within(row).getByText('Ring')).toHaveClass('tag')

    const row2 = within(table).getByText('Westkante').closest('tr')!
    expect(within(row2).getByText('~')).toHaveAttribute('title', '~ normal')
    expect(screen.getByText('160 Einträge')).toBeInTheDocument()
  })

  it('Filter routes by grade range', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?view=list')
    await screen.findByRole('grid', { name: 'Wege' })
    await choose(user, /Grad von/, 'IV')
    await choose(user, /Grad bis/, 'VI')
    await user.click(screen.getByRole('button', { name: 'Filtern' }))

    await waitFor(() => expect(currentUrl(history)).toBe('/wege?view=list&grdmin=5&grdmax=7'))
    await waitFor(() => {
      const last = wegeRequests(spy).at(-1)!
      expect(last.searchParams.get('grdx_min')).toBe('5')
      expect(last.searchParams.get('grdx_max')).toBe('7')
      expect(last.searchParams.get('page')).toBe('1')
    })
  })

  it('applies the text search with Enter', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?view=list')
    await screen.findByRole('grid', { name: 'Wege' })
    await user.type(screen.getByRole('searchbox', { name: 'Suche' }), 'Kante{Enter}')
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?view=list&q=Kante'))
  })

  it('Reload restores filtered page (backward-compatible deep link with page)', async () => {
    const spy = api()
    renderApp('/wege?gebiet=12&grdmin=5&grdmax=9&page=3')
    await screen.findByRole('grid', { name: 'Wege' })
    const req = wegeRequests(spy).at(-1)!
    expect(Object.fromEntries(req.searchParams)).toEqual({
      page: '3',
      page_size: '50',
      gebiet_id: '12',
      grdx_min: '5',
      grdx_max: '9',
    })
    expect(screen.getByRole('button', { name: /Gebiet$/ })).toHaveTextContent('Schrammsteine')
    expect(screen.getByRole('button', { name: /Grad von/ })).toHaveTextContent('IV')
    expect(screen.getByRole('button', { name: /Grad bis/ })).toHaveTextContent('VIIb')
    expect(screen.getByRole('button', { name: '3' })).toHaveAttribute('aria-current', 'page')
  })

  it('pagination moves to another page via the URL', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?gebiet=12&view=list')
    await screen.findByRole('grid', { name: 'Wege' })
    await user.click(screen.getByRole('button', { name: 'Nächste Seite' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?gebiet=12&view=list&page=2'))
  })

  it('Route detail content shows o.U., RP, original grade with scale, and quality (never Onsight)', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?view=list')
    await user.click(await screen.findByText('Alter Weg'))
    const pane = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await within(pane).findByText('Durch den Kamin zum Gipfel.')
    expect(currentUrl(history)).toBe('/wege?view=list&sel=weg%3A7')
    expect(pane).toHaveTextContent('Schrammtorwächter · Schrammsteine · Sächsische Schweiz')
    expect(pane).toHaveTextContent('Ohne Unterstützung (o.U.)')
    expect(pane).toHaveTextContent('V')
    expect(pane).not.toHaveTextContent('Onsight')
    expect(pane).toHaveTextContent('Rotpunkt')
    expect(pane).toHaveTextContent('Originalgrad')
    expect(pane).toHaveTextContent('5+ (UIAA)')
    expect(pane).toHaveTextContent('Qualität')
    expect(pane).toHaveTextContent('★★ sehr gut')
    for (const tag of ['Kamin', 'Ring', 'Ausdauer', 'senkrecht']) expect(within(pane).getByText(tag)).toHaveClass('tag')
    expect(pane).toHaveTextContent('Crux')
    expect(pane).toHaveTextContent('Ausstieg')
    expect(pane).not.toHaveTextContent('Tipp')
    expect(pane).toHaveTextContent('Begehungen (2)')
    expect(pane).toHaveTextContent('2024-05-17')
    expect(pane).toHaveTextContent('Erika Berg, Max Muster')
  })

  it('supports legacy ?weg=7 deep links and omits empty scale suffix when GRDO has no SKALA name', async () => {
    api({
      '/wege/7': { ...fx.wegDetail, GRDO: '6-', SKALA: null, SKALA_AKZ: null, GRAD_OU_TEXT: null, GRDXOU: null },
    })
    renderApp('/wege?weg=7')
    const pane = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await within(pane).findByText('Originalgrad')
    expect(pane).toHaveTextContent('6-')
    expect(pane).not.toHaveTextContent('()')
    expect(pane).not.toHaveTextContent('Ohne Unterstützung (o.U.)')
  })

  it('marks foreign ascents in route detail and keeps them openable', async () => {
    api({
      '/personen': fx.personen,
      '/begehungen': fx.page(fx.begehungList),
      '/begehungen/tree': fx.begehungTree,
      '/begehungen/17': { ...fx.begehungDetail, ID: 17, DATUM: '1906-04-01', seilschaft: [] },
    })
    const user = userEvent.setup()
    const { history } = renderApp('/wege?weg=7')
    const table = await screen.findByRole('table', { name: 'Begehungen des Weges' })
    const own = within(table).getByText('2024-05-17').closest('tr')!
    const foreign = within(table).getByText('1906-04-01').closest('tr')!
    expect(own).not.toHaveClass('foreign')
    expect(within(own).queryByText('fremd')).toBeNull()
    expect(foreign).toHaveClass('foreign')
    expect(within(foreign).getByText('fremd')).toHaveClass('tag')

    await user.click(foreign)
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen?beg=17'))
    expect(await screen.findByRole('dialog')).toHaveTextContent('1906-04-01')
  })

  it('shows filters, table and route detail in English, keeping database content', async () => {
    api()
    const user = userEvent.setup()
    renderApp('/wege?view=list', { lang: 'en' })
    const table = await screen.findByRole('grid', { name: 'Routes' })
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual([
      'Order',
      'Country',
      'Region',
      'Area',
      'Summit',
      'Route',
      'Grade',
      'Quality',
      'Character',
      'Protection',
      'Asc.',
    ])
    const row = within(table).getByText('Alter Weg').closest('tr')!
    for (const tag of ['Kamin', 'Riss', 'Ring']) expect(within(row).getByText(tag)).toHaveClass('tag')
    expect(screen.getByText('160 entries')).toBeInTheDocument()
    for (const label of [/Country$/, /Region$/, /Area$/, /Grade from$/, /Grade to$/]) {
      expect(screen.getAllByRole('button', { name: label }).some((button) => button.getAttribute('aria-haspopup') === 'listbox')).toBe(true)
    }
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveAttribute('placeholder', 'Route or summit name…')
    expect(screen.getByRole('checkbox', { name: 'Only my ascents' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Filter' })).toBeInTheDocument()
    expect(screen.getByRole('radiogroup', { name: 'View' })).toBeInTheDocument()

    await user.click(row)
    const pane = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await within(pane).findByText('Durch den Kamin zum Gipfel.')
    for (const text of [
      'Rating',
      'Without support (o.U.)',
      'Redpoint',
      'Original grade',
      '5+ (UIAA)',
      'Quality',
      '★★ very good',
      'Character',
      'Description',
      'Crux',
      'Ascents (2)',
    ]) {
      expect(pane).toHaveTextContent(text)
    }
    expect(pane).not.toHaveTextContent('Onsight')
    const ascents = within(pane).getByRole('table', { name: 'Ascents of the route' })
    expect(within(ascents).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Date', 'Partners', 'Style'])
    expect(within(pane).getByText('Ausdauer')).toHaveClass('tag')
  })

  it('marks foreign ascents in English', async () => {
    api()
    renderApp('/wege?weg=7', { lang: 'en' })
    const table = await screen.findByRole('table', { name: 'Ascents of the route' })
    const foreign = within(table).getByText('1906-04-01').closest('tr')!
    expect(within(foreign).getByText('other')).toHaveClass('tag')
  })

  it('omits empty guidebook/closure/variant/note sections and renders inline GRDSP & GRDO in list and tree', async () => {
    api({
      '/wege': fx.page([
        { ...fx.wegList[0]!, GRDSP: 2, GRDSP_TEXT: '2', GRDO: '4-' },
        { ...fx.wegList[1]!, GRDX: 0, GRAD_TEXT: null, GRDSP: 3, GRDSP_TEXT: '3', GRDO: null },
      ]),
      '/wege/tree': (url: URL) => {
        if (url.searchParams.get('level') === 'wege') {
          return {
            level: 'wege',
            items: [
              {
                ID: 7,
                WEG: 'Alter Weg',
                NAME2: null,
                GRDX: 5,
                GRAD_TEXT: 'IV',
                GRDXOU: null,
                GRAD_OU_TEXT: null,
                GRDXRP: null,
                GRAD_RP_TEXT: null,
                GRDSP: 2,
                GRDSP_TEXT: '2',
                GRDO: '4-',
                STATUS: 0,
                STATUS_TEXT: null,
                QW: 2,
                N_BEGEHUNGEN: 3,
                CHARAKTER: null,
                SICHERUNG: null,
              },
            ],
          }
        }
        return fx.wegTree(url)
      },
    })
    const { history } = renderApp('/wege?view=list&sel=weg%3A7')

    const table = await screen.findByRole('grid', { name: 'Wege' })
    expect(table).toHaveTextContent('2 / IV [4-]')
    expect(within(table).getByText('Westkante').closest('tr')!).toHaveTextContent('3')

    const pane = await screen.findByRole('complementary', { name: 'Alter Weg' })
    expect(pane).not.toHaveTextContent('Kletterführer')
    expect(pane).not.toHaveTextContent('Varianten')
    expect(pane).not.toHaveTextContent('Notiz')
    expect(within(pane).queryByRole('status')).toBeNull()
    expect(currentUrl(history)).toBe('/wege?view=list&sel=weg%3A7')
  })
})
