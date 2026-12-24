import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function api() {
  return mockApi({
    '/gebiete': fx.gebiete,
    '/grade_lookup': fx.grades,
    '/wege': (url: URL) => {
      const pageNo = Number(url.searchParams.get('page') ?? 1)
      return fx.page(fx.wegList, pageNo, 160)
    },
    '/wege/7': fx.wegDetail,
  })
}

const wegeRequests = (spy: ReturnType<typeof api>) =>
  spy.mock.calls.map(([input]) => new URL(String(input), 'http://localhost')).filter((u) => u.pathname === '/api/wege')

async function choose(user: ReturnType<typeof userEvent.setup>, field: RegExp, option: string) {
  await user.click(screen.getByRole('button', { name: field }))
  await user.click(await screen.findByRole('option', { name: option }))
}

describe('Wege view', () => {
  it('lists routes with grade, tags and ascent count', async () => {
    api()
    renderApp('/wege')
    const table = await screen.findByRole('table', { name: 'Wege' })
    const row = within(table).getByText('Alter Weg').closest('tr')!
    expect(row).toHaveTextContent('Schrammsteine')
    expect(within(row).getByText('IV')).toHaveClass('grade')
    expect(within(row).getByText('Kamin')).toHaveClass('tag')
    expect(within(row).getByText('Riss')).toHaveClass('tag')
    expect(within(row).getByText('Ring')).toHaveClass('tag')
    expect(screen.getByText('160 Einträge')).toBeInTheDocument()
  })

  it('Filter routes by grade range', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege')
    await screen.findByRole('table', { name: 'Wege' })
    await choose(user, /Grad von/, 'IV')
    await choose(user, /Grad bis/, 'VI')
    await user.click(screen.getByRole('button', { name: 'Filtern' }))

    await waitFor(() => expect(currentUrl(history)).toBe('/wege?grdmin=5&grdmax=7'))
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
    const { history } = renderApp('/wege')
    await screen.findByRole('table', { name: 'Wege' })
    await user.type(screen.getByRole('searchbox', { name: 'Suche' }), 'Kante{Enter}')
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?q=Kante'))
  })

  it('Reload restores filtered page', async () => {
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
    const { history } = renderApp('/wege?gebiet=12')
    await screen.findByRole('table', { name: 'Wege' })
    await user.click(screen.getByRole('button', { name: 'Nächste Seite' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?gebiet=12&page=2'))
  })

  it('Route detail content', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/wege')
    await user.click(await screen.findByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Durch den Kamin zum Gipfel.')
    expect(currentUrl(history)).toBe('/wege?weg=7')
    expect(dialog).toHaveTextContent('Schrammtorwächter · Schrammsteine · Sächsische Schweiz')
    expect(dialog).toHaveTextContent('Rotpunkt')
    expect(dialog).toHaveTextContent('Qualität')
    expect(dialog).toHaveTextContent('★★★★ sehr gut')
    for (const tag of ['Kamin', 'Ring', 'Ausdauer', 'senkrecht']) expect(within(dialog).getByText(tag)).toHaveClass('tag')
    expect(dialog).toHaveTextContent('Crux')
    expect(dialog).toHaveTextContent('Ausstieg')
    expect(dialog).not.toHaveTextContent('Tipp')
    expect(dialog).toHaveTextContent('Begehungen (2)')
    expect(dialog).toHaveTextContent('2024-05-17')
    expect(dialog).toHaveTextContent('Erika Berg, Max Muster')
  })

  it('marks foreign ascents in route detail and keeps them openable', async () => {
    mockApi({
      '/gebiete': fx.gebiete,
      '/grade_lookup': fx.grades,
      '/personen': fx.personen,
      '/wege': fx.page(fx.wegList),
      '/wege/7': fx.wegDetail,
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
    renderApp('/wege', { lang: 'en' })
    const table = await screen.findByRole('table', { name: 'Routes' })
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual([
      'Area',
      'Summit',
      'Route',
      'Grade',
      'Character',
      'Protection',
      'Asc.',
    ])
    const row = within(table).getByText('Alter Weg').closest('tr')!
    for (const tag of ['Kamin', 'Riss', 'Ring']) expect(within(row).getByText(tag)).toHaveClass('tag')
    expect(screen.getByText('160 entries')).toBeInTheDocument()
    for (const label of [/Area$/, /Grade from$/, /Grade to$/]) expect(screen.getByRole('button', { name: label })).toBeInTheDocument()
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveAttribute('placeholder', 'Route or summit name…')
    expect(screen.getByRole('button', { name: 'Filter' })).toBeInTheDocument()

    await user.click(row)
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Durch den Kamin zum Gipfel.')
    for (const text of ['Rating', 'Redpoint', 'Quality', '★★★★ very good', 'Character', 'Description', 'Crux', 'Ascents (2)']) {
      expect(dialog).toHaveTextContent(text)
    }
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
