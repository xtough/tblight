import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'
import { filterGebiete } from './GebieteView.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

const api = () =>
  mockApi({
    '/regionen': fx.regionen,
    '/gebiete': fx.gebiete,
    '/gipfel': fx.page(fx.gipfelList),
    '/gipfel/88': fx.gipfelDetail,
    '/wege/7': fx.wegDetail,
  })

const cardNames = () =>
  screen.queryAllByRole('button').filter((b) => b.className.includes('card')).map((b) => b.querySelector('span')?.textContent)

describe('filterGebiete', () => {
  it('filters by region and case-insensitive name', () => {
    expect(filterGebiete(fx.gebiete, { region: 1, q: 'SCHRAMM' }).map((g) => g.ID)).toEqual([12])
    expect(filterGebiete(fx.gebiete, {}).length).toBe(3)
    expect(filterGebiete(fx.gebiete, { region: 2 }).map((g) => g.ID)).toEqual([20])
  })
})

describe('Gebiete & Gipfel view', () => {
  it('Filter areas by region and text', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/gebiete')
    await screen.findByText('Schrammsteine')
    expect(cardNames()).toEqual(['Schrammsteine', 'Rathen', 'Dahner Felsenland'])

    await user.click(screen.getByRole('button', { name: /Region/ }))
    await user.click(await screen.findByRole('option', { name: 'Sächsische Schweiz' }))
    await waitFor(() => expect(cardNames()).toEqual(['Schrammsteine', 'Rathen']))

    const search = screen.getByRole('searchbox', { name: 'Suche' })
    expect(search).toHaveAttribute('placeholder', 'Gebiet…')
    await user.type(search, 'rat')
    await waitFor(() => expect(cardNames()).toEqual(['Rathen']))
    expect(currentUrl(history)).toBe('/gebiete?region=1&q=rat')
  })

  it('No matching areas', async () => {
    api()
    renderApp('/gebiete?q=gibtsnicht')
    expect(await screen.findByText('Keine Gebiete gefunden.')).toBeInTheDocument()
  })

  it('Drill down from area to summit detail', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/gebiete')
    await user.click(await screen.findByText('Schrammsteine'))
    await waitFor(() => expect(currentUrl(history)).toBe('/gebiete/12'))

    const table = await screen.findByRole('table', { name: 'Gipfel' })
    expect(within(table).getByText('Wächter')).toBeInTheDocument()
    await user.click(within(table).getByText('Schrammtorwächter'))

    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Alter Weg')
    expect(dialog).toHaveTextContent('Schrammtorwächter')
    expect(dialog).toHaveTextContent('Schrammsteine · Sächsische Schweiz')
    expect(dialog).toHaveTextContent('410 m Höhe')
    expect(dialog).toHaveTextContent('Aussichtsreich')
    expect(dialog).toHaveTextContent('Routen (2)')
    expect(within(dialog).getByText('VIIb')).toHaveClass('grade')
    expect(currentUrl(history)).toBe('/gebiete/12?gipfel=88')
  })

  it('opens the route detail from the summit detail; back returns to the summit', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/gebiete/12?gipfel=88')
    const dialog = await screen.findByRole('dialog')
    await user.click(await within(dialog).findByText('Alter Weg'))
    await waitFor(() => expect(screen.getByRole('dialog')).toHaveTextContent('Durch den Kamin zum Gipfel.'))
    expect(currentUrl(history)).toBe('/gebiete/12?gipfel=88&weg=7')

    act(() => history.back())
    await waitFor(() => expect(screen.getByRole('dialog')).toHaveTextContent('Routen (2)'))
  })

  it('Back returns from a drill-down step', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/gebiete?region=1&q=schramm')
    await user.click(await screen.findByText('Schrammsteine'))
    await screen.findByRole('table', { name: 'Gipfel' })

    act(() => history.back())
    await waitFor(() => expect(cardNames()).toEqual(['Schrammsteine']))
    expect(screen.getByRole('searchbox', { name: 'Suche' })).toHaveValue('schramm')
    expect(screen.getByRole('button', { name: /Region/ })).toHaveTextContent('Sächsische Schweiz')
  })

  it('shows areas, summits and summit detail in English, keeping database content', async () => {
    api()
    const user = userEvent.setup()
    renderApp('/gebiete', { lang: 'en' })
    const card = (await screen.findByText('Schrammsteine')).closest('button')!
    expect(card).toHaveTextContent('Sächsische Schweiz · 80 summits · 1,500 routes')
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveAttribute('placeholder', 'Area…')
    expect(screen.getByRole('button', { name: /Region/ })).toHaveTextContent('All regions')

    await user.click(card)
    expect(await screen.findByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Areas')
    const table = await screen.findByRole('table', { name: 'Summits' })
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Summit', 'Type', 'Routes', 'Ascents'])
    const row = within(table).getByText('Schrammtorwächter').closest('tr')!
    expect(within(row).getByText('Gipfel')).toHaveClass('tag')

    await user.click(row)
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Alter Weg')
    expect(dialog).toHaveTextContent('Height 410 m')
    expect(dialog).toHaveTextContent('Routes (2)')
    expect(within(dialog).getByRole('table', { name: 'Routes of the summit' })).toBeInTheDocument()
    expect(within(dialog).getByRole('heading', { name: 'Note' })).toBeInTheDocument()
    expect(dialog).toHaveTextContent('Aussichtsreich')
  })

  it('shows an English empty state', async () => {
    api()
    renderApp('/gebiete?q=gibtsnicht', { lang: 'en' })
    expect(await screen.findByText('No areas found.')).toBeInTheDocument()
  })
})
