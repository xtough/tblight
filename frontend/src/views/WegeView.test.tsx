import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function api(overrides: Parameters<typeof mockApi>[0] = {}) {
  return mockApi({
    '/laender': fx.laender,
    '/regionen': fx.regionen,
    '/gebiete': fx.gebiete,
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
    .mock.calls.map(([input]) => new URL(String(input), 'http://localhost'))
    .filter((u) => u.pathname === '/api/wege')

const treeRequests = (spy: ReturnType<typeof api>) =>
  spy
    .mock.calls.map(([input]) => new URL(String(input), 'http://localhost'))
    .filter((u) => u.pathname === '/api/wege/tree')

async function choose(user: ReturnType<typeof userEvent.setup>, field: RegExp, option: string) {
  await user.click(screen.getByRole('button', { name: field }))
  await user.click(await screen.findByRole('option', { name: option }))
}

describe('Wege view', () => {
  it('lazily expands Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege and opens route detail', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege')

    const tree = await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(within(tree).getByText('Deutschland')).toBeInTheDocument()
    expect(within(tree).queryByText('Sächsische Schweiz')).toBeNull()

    await user.click(within(tree).getByText('Deutschland'))
    await within(tree).findByText('Sächsische Schweiz')

    await user.click(within(tree).getByText('Sächsische Schweiz'))
    await within(tree).findByText('Schrammsteine')

    await user.click(within(tree).getByText('Schrammsteine'))
    // Area shows both its Gipfelgruppe and its ungrouped summit directly underneath
    await within(tree).findByText('Gruppe am Falkenstein')
    expect(within(tree).getByText('Schrammtorwächter')).toBeInTheDocument()

    // Expand the Gipfelgruppe -> Falkenstein -> Turnerweg
    await user.click(within(tree).getByText('Gruppe am Falkenstein'))
    await within(tree).findByText('Falkenstein')
    await user.click(within(tree).getByText('Falkenstein'))
    await within(tree).findByText('Turnerweg')
    expect(within(tree).getByText('★★★')).toBeInTheDocument()

    // Expand ungrouped summit -> Alter Weg & Westkante with distinct quality symbols
    await user.click(within(tree).getByText('Schrammtorwächter'))
    await within(tree).findByText('Alter Weg')
    expect(within(tree).getByText('★★')).toBeInTheDocument()
    expect(within(tree).getByText('~')).toBeInTheDocument()

    // Clicking a route opens its detail panel
    await user.click(within(tree).getByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Durch den Kamin zum Gipfel.')
    expect(currentUrl(history)).toBe('/wege?weg=7')

    // Confirmed lazy queries happened one level at a time
    expect(treeRequests(spy).map((u) => u.searchParams.get('level'))).toContain('gebiet_children')
    expect(treeRequests(spy).map((u) => u.searchParams.get('level'))).toContain('gruppe_gipfel')
  })

  it('auto-expands filtered geographic ancestors in tree mode', async () => {
    api()
    renderApp('/wege?gebiet=12')
    const tree = await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    // Ancestors Deutschland -> Sächsische Schweiz -> Schrammsteine auto-expand to show area children
    await within(tree).findByText('Gruppe am Falkenstein')
    expect(within(tree).getByText('Schrammtorwächter')).toBeInTheDocument()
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
    await screen.findByRole('table', { name: 'Wege' })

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
    await screen.findByRole('table', { name: 'Wege' })

    // Selecting Deutschland scopes Region options (Adersbach is excluded)
    await choose(user, /Land$/, 'Deutschland')
    await user.click(screen.getByRole('button', { name: /Region$/ }))
    expect(await screen.findByRole('option', { name: 'Sächsische Schweiz' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'Adersbach' })).toBeNull()
    await user.click(screen.getByRole('option', { name: 'Sächsische Schweiz' }))

    // Selecting Sächsische Schweiz scopes Gebiet options (Dahner Felsenland is excluded)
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
    const table = await screen.findByRole('table', { name: 'Wege' })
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
    await screen.findByRole('table', { name: 'Wege' })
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
    await screen.findByRole('table', { name: 'Wege' })
    await user.type(screen.getByRole('searchbox', { name: 'Suche' }), 'Kante{Enter}')
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?view=list&q=Kante'))
  })

  it('Reload restores filtered page (backward-compatible deep link with page)', async () => {
    const spy = api()
    renderApp('/wege?gebiet=12&grdmin=5&grdmax=9&page=3')
    await screen.findByRole('table', { name: 'Wege' })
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
    await screen.findByRole('table', { name: 'Wege' })
    await user.click(screen.getByRole('button', { name: 'Nächste Seite' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?gebiet=12&view=list&page=2'))
  })

  it('Route detail content shows o.U., RP, original grade with scale, and quality (never Onsight)', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?view=list')
    await user.click(await screen.findByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Durch den Kamin zum Gipfel.')
    expect(currentUrl(history)).toBe('/wege?view=list&weg=7')
    expect(dialog).toHaveTextContent('Schrammtorwächter · Schrammsteine · Sächsische Schweiz')
    expect(dialog).toHaveTextContent('Ohne Unterstützung (o.U.)')
    expect(dialog).toHaveTextContent('V')
    expect(dialog).not.toHaveTextContent('Onsight')
    expect(dialog).toHaveTextContent('Rotpunkt')
    expect(dialog).toHaveTextContent('Originalgrad')
    expect(dialog).toHaveTextContent('5+ (UIAA)')
    expect(dialog).toHaveTextContent('Qualität')
    expect(dialog).toHaveTextContent('★★ sehr gut')
    for (const tag of ['Kamin', 'Ring', 'Ausdauer', 'senkrecht']) expect(within(dialog).getByText(tag)).toHaveClass('tag')
    expect(dialog).toHaveTextContent('Crux')
    expect(dialog).toHaveTextContent('Ausstieg')
    expect(dialog).not.toHaveTextContent('Tipp')
    expect(dialog).toHaveTextContent('Begehungen (2)')
    expect(dialog).toHaveTextContent('2024-05-17')
    expect(dialog).toHaveTextContent('Erika Berg, Max Muster')
  })

  it('Route detail omits empty scale suffix when GRDO has no SKALA name', async () => {
    api({
      '/wege/7': { ...fx.wegDetail, GRDO: '6-', SKALA: null, SKALA_AKZ: null, GRAD_OU_TEXT: null, GRDXOU: null },
    })
    renderApp('/wege?weg=7')
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Originalgrad')
    expect(dialog).toHaveTextContent('6-')
    expect(dialog).not.toHaveTextContent('()')
    expect(dialog).not.toHaveTextContent('Ohne Unterstützung (o.U.)')
  })

  it('marks foreign ascents in route detail and keeps them openable', async () => {
    api({
      '/personen': fx.personen,
      '/begehungen': fx.page(fx.begehungList),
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
    const table = await screen.findByRole('table', { name: 'Routes' })
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual([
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
      expect(screen.getByRole('button', { name: label })).toBeInTheDocument()
    }
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveAttribute('placeholder', 'Route or summit name…')
    expect(screen.getByRole('button', { name: 'Filter' })).toBeInTheDocument()
    expect(screen.getByRole('radiogroup', { name: 'View' })).toBeInTheDocument()

    await user.click(row)
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Durch den Kamin zum Gipfel.')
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
      expect(dialog).toHaveTextContent(text)
    }
    expect(dialog).not.toHaveTextContent('Onsight')
    const ascents = within(dialog).getByRole('table', { name: 'Ascents of the route' })
    expect(within(ascents).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Date', 'Partners', 'Style'])
    expect(within(dialog).getByText('Ausdauer')).toHaveClass('tag')
  })

  it('marks foreign ascents in English', async () => {
    api()
    renderApp('/wege?weg=7', { lang: 'en' })
    const table = await screen.findByRole('table', { name: 'Ascents of the route' })
    const foreign = within(table).getByText('1906-04-01').closest('tr')!
    expect(within(foreign).getByText('other')).toHaveClass('tag')
  })
})
