import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp, requestUrl } from '../test/render.tsx'
import { yearOptions } from './BegehungenView.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function api() {
  return mockApi({
    '/owner': fx.owner,
    '/personen': fx.personen,
    '/begehungen': (url: URL) => {
      const onlyMine = url.searchParams.get('only_mine') !== 'false'
      const items = onlyMine
        ? fx.begehungList
        : [
            ...fx.begehungList,
            {
              ID: 17,
              DATUM: '1906-04-01',
              WEG: 'Alter Weg',
              GRDX: 5,
              GRAD_TEXT: 'IV',
              GIPFEL: 'Schrammtorwächter',
              GEBIET: 'Schrammsteine',
              PARTNER: 'Oscar Schuster',
              STIL: null,
              VERSUCH: false,
              EIGENE: false,
              OWNER_ROLE: 'other' as const,
            },
          ]
      return fx.page(items)
    },
    '/begehungen/tree': fx.begehungTree,
    '/begehungen/zeit/2024': fx.begehungYearDetail,
    '/begehungen/zeit/2024/5': fx.begehungMonthDetail,
    '/begehungen/zeit/2024/5/17': fx.begehungDayDetail,
    '/begehungen/501': fx.begehungDetail,
  })
}

describe('yearOptions', () => {
  it('lists years from the current year down to 1900', () => {
    const years = yearOptions(2026)
    expect(years[0]).toEqual({ value: 2026, label: '2026' })
    expect(years.at(-1)).toEqual({ value: 1900, label: '1900' })
    expect(years).toHaveLength(127)
  })
})

describe('Begehungen temporal drill-down', () => {
  it.each(['list', 'day'])('renders distinct, duplicate, empty and standalone original grades in %s mode', async (mode) => {
    const variants = [
      { GRDX: 5, GRAD_TEXT: 'IV', GRDO: '4-' },
      { GRDX: 5, GRAD_TEXT: 'IV', GRDO: 'IV' },
      { GRDX: 5, GRAD_TEXT: 'IV', GRDO: null },
      { GRDX: 0, GRAD_TEXT: null, GRDO: '6a' },
    ]
    const items = variants.map((grade, i) => ({ ...fx.begehungDayDetail.items[0]!, ...grade, ID: 501 + i, WEG: `Grade test ${i}`, POSNR: i + 1 }))
    mockApi({
      '/owner': fx.owner, '/personen': fx.personen, '/begehungen': fx.page(items),
      '/begehungen/tree': fx.begehungTree, '/begehungen/zeit/2024/5/17': { ...fx.begehungDayDetail, items },
    })
    renderApp(mode === 'list' ? '/begehungen?view=list' : '/begehungen/2024/05/17')
    const table = await screen.findByRole(mode === 'list' ? 'table' : 'grid', { name: mode === 'list' ? 'Begehungen' : 'Begehungen dieses Tages' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows[0]).toHaveTextContent('IV [4-]')
    expect(rows[1]).toHaveTextContent('IV')
    expect(rows[1]).not.toHaveTextContent('[IV]')
    expect(rows[2]).not.toHaveTextContent('[')
    expect(rows[3]).toHaveTextContent('6a')
    expect(rows.map((row) => within(row).getByText(/Grade test/).textContent)).toEqual(['Grade test 0', 'Grade test 1', 'Grade test 2', 'Grade test 3'])
  })
  it('renders temporal tree by default with owner-only toggle checked and lets user toggle all records', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen')

    const tree = await screen.findByRole('treegrid', { name: 'Begehungen nach Datum' })
    expect(within(tree).getByText('2024')).toBeInTheDocument()
    expect(within(tree).queryByText('1906')).toBeNull()

    const toggle = screen.getByRole('checkbox', { name: 'Nur meine Begehungen' })
    expect(toggle).toBeChecked()

    await user.click(toggle)
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen?all=1'))
    expect(await screen.findByText('1906')).toBeInTheDocument()
    expect(
      spy.mock.calls.some(([input]) => {
        const u = requestUrl(input)
        return u.pathname === '/api/begehungen/tree' && u.searchParams.get('only_mine') === 'false'
      }),
    ).toBe(true)
  })

  it('opens Year detail pane with calendar heatmap and navigates to Day on heatmap cell click', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024')

    const heatmap = await screen.findByRole('region', { name: 'Aktivitätskalender für 2024' })
    const dayCell = within(heatmap).getByRole('button', { name: /17\.05\.2024/ })
    await user.click(dayCell)

    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen/2024/05/17'))
    expect(await screen.findByText('Frühlingstag')).toBeInTheDocument()
  })

  it('restores deep link /begehungen/2024/05/17 with expanded tree, breadcrumb, POSNR order, day note, and back-navigable ascent detail', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen/2024/05/17')

    const nav = await screen.findByRole('navigation', { name: 'Zeitpfad' })
    expect(within(nav).getByRole('button', { name: 'Alle Jahre' })).toBeInTheDocument()
    expect(within(nav).getByRole('button', { name: '2024' })).toBeInTheDocument()
    expect(within(nav).getByRole('button', { name: 'Mai' })).toBeInTheDocument()

    // Day note visible
    expect(await screen.findByText('Frühlingstag')).toBeInTheDocument()
    expect(screen.getByText('Perfekte Reibung')).toBeInTheDocument()

    // Day ascents listed in POSNR order (Alter Weg first, Westkante second with attempt badge)
    const table = screen.getByRole('grid', { name: 'Begehungen dieses Tages' })
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows[0]).toHaveTextContent('Alter Weg')
    expect(rows[1]).toHaveTextContent('Westkante')
    expect(within(rows[1]!).getByText('Versuch')).toHaveClass('tag')

    // Click ascent -> opens modal detail with ?beg=501; browser back closes panel and keeps day open
    await user.click(within(table).getByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Seilschaft')
    expect(currentUrl(history)).toBe('/begehungen/2024/05/17?beg=501')

    history.back()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(currentUrl(history)).toBe('/begehungen/2024/05/17')

    // Click ancestor breadcrumb '2024' -> navigates up to /begehungen/2024
    await user.click(within(nav).getByRole('button', { name: '2024' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen/2024'))
    expect(await screen.findByRole('region', { name: 'Aktivitätskalender für 2024' })).toBeInTheDocument()
  })

  it('shows invalid date state cleanly for impossible calendar dates', async () => {
    api()
    renderApp('/begehungen/2024/02/31')
    expect(await screen.findByRole('heading', { name: 'Ungültiges Datum.' })).toBeInTheDocument()
  })
})

describe('Begehungen list mode (?view=list)', () => {
  it('lists ascents with date, route, grade, style, attempt marker, foreign marker when all=1, and filters by person & year', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen?view=list')

    const table = await screen.findByRole('table', { name: 'Begehungen' })
    const row = within(table).getByText('Alter Weg').closest('tr')!
    expect(row).toHaveTextContent('2024-05-17')
    expect(within(row).getByText('af')).toHaveClass('tag')
    expect(row).toHaveTextContent('Erika Berg,Max Muster')
    expect(within(row).queryByText('Versuch')).toBeNull()

    const attempt = within(table).getByText('Westkante').closest('tr')!
    expect(within(attempt).getByText('Versuch')).toHaveClass('tag')

    // Uncheck owner toggle -> includes non-owner record with 'fremd' marker
    await user.click(screen.getByRole('checkbox', { name: 'Nur meine Begehungen' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen?all=1&view=list'))
    expect(await screen.findByText('Oscar Schuster')).toBeInTheDocument()
    const foreignRow = screen.getByText('Oscar Schuster').closest('tr')!
    expect(within(foreignRow).getByText('fremd')).toHaveClass('tag')

    // Filter by person and year
    await user.click(screen.getByRole('button', { name: /Person$/ }))
    expect(await screen.findByRole('option', { name: 'Erika Berg (400)' })).toBeInTheDocument()
    await user.click(await screen.findByRole('option', { name: 'Max Muster (2987)' }))
    await user.click(screen.getByRole('button', { name: /Jahr$/ }))
    await user.click(await screen.findByRole('option', { name: '2024' }))
    await user.click(screen.getByRole('button', { name: 'Filtern' }))

    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen?person=83&jahr=2024&all=1&view=list'))
    await waitFor(() => {
      const last = spy.mock.calls
        .map(([input]) => requestUrl(input))
        .filter((u) => u.pathname === '/api/begehungen')
        .at(-1)!
      expect(last.searchParams.get('person_id')).toBe('83')
      expect(last.searchParams.get('year')).toBe('2024')
      expect(last.searchParams.get('only_mine')).toBe('false')
    })
  })

  it('shows English labels in list mode and temporal breadcrumbs while preserving database content', async () => {
    api()
    const user = userEvent.setup()
    renderApp('/begehungen?view=list', { lang: 'en' })
    const table = await screen.findByRole('table', { name: 'Ascents' })
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual([
      'Date',
      'Area',
      'Summit',
      'Route',
      'Grade',
      'Style',
      'Partners',
    ])
    const attempt = within(table).getByText('Westkante').closest('tr')!
    expect(within(attempt).getByText('Attempt')).toHaveClass('tag')

    await user.click(within(table).getByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    const team = await within(dialog).findByRole('grid', { name: 'Rope team' })
    expect(within(team).getAllByRole('columnheader').map((h) => h.textContent)).toEqual([
      'Order',
      'Person',
      'Role',
      'Style',
      'Grade',
    ])
    expect(within(team).getByText('Max Muster', { exact: false }).closest('tr')).toHaveTextContent('Vorstieg')
  })
})
