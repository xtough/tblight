import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { STORAGE_KEY } from '../i18n/lang.ts'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function wegeApi() {
  return mockApi({
    '/owner': fx.owner,
    '/laender': fx.laender,
    '/regionen': fx.regionen,
    '/gebiete': fx.gebiete,
    '/gebiete/12': fx.gebietDetail,
    '/grade_lookup': fx.grades,
    '/personen': fx.personen,
    '/wege': (url: URL) => fx.page(fx.wegList, Number(url.searchParams.get('page') ?? 1), 160),
    '/wege/tree': fx.wegTree,
    '/wege/7': fx.wegDetail,
    '/begehungen': fx.page(fx.begehungList),
    '/begehungen/tree': fx.begehungTree,
  })
}

describe('Layout and NavTabs', () => {
  it('marks the tab of the current route as active and renders the German brand heading', async () => {
    mockApi({})
    renderApp('/wege')
    const tab = await screen.findByRole('link', { name: 'Gebiete & Wege' })
    expect(tab).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Statistik' })).not.toHaveAttribute('aria-current')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Tourenbuch light Klettertagebuch')
  })

  it('keeps the unified tab active when redirected from a legacy /gebiete/:id link', async () => {
    wegeApi()
    renderApp('/gebiete/12')
    expect(await screen.findByRole('link', { name: 'Gebiete & Wege' })).toHaveAttribute('aria-current', 'page')
  })

  it('creates history entries for tab navigation; back returns to the previous tab', async () => {
    mockApi({})
    const user = userEvent.setup()
    const { history } = renderApp('/wege')
    await user.click(await screen.findByRole('link', { name: 'Begehungen' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen'))
    await user.click(screen.getByRole('link', { name: 'Statistik' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/statistik'))

    history.back()
    await waitFor(() => expect(screen.getByRole('link', { name: 'Begehungen' })).toHaveAttribute('aria-current', 'page'))
    expect(currentUrl(history)).toBe('/begehungen')
  })

  it('shows the header and five navigation tabs in English', async () => {
    mockApi({})
    renderApp('/wege', { lang: 'en' })
    const nav = await screen.findByRole('navigation', { name: 'Main navigation' })
    expect(within(nav).getAllByRole('link').map((link) => link.textContent)).toEqual([
      'Areas & routes',
      'Ascents',
      'Persons',
      'Statistics',
      'Database',
    ])
    expect(within(nav).getByRole('link', { name: 'Areas & routes' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Tourenbuch light Climbing logbook')
  })
})

describe('Language switch', () => {
  it('marks the active language as selected', async () => {
    mockApi({})
    renderApp('/wege')
    const group = await screen.findByRole('radiogroup', { name: 'Sprache' })
    expect(within(group).getByRole('radio', { name: 'Deutsch' })).toBeChecked()
    expect(within(group).getByRole('radio', { name: 'English' })).not.toBeChecked()
    expect(within(group).getByRole('radio', { name: 'English' })).toHaveAttribute('lang', 'en')
  })

  it('switches a filtered, paginated list to English without changing the URL', async () => {
    wegeApi()
    const user = userEvent.setup()
    const { history } = renderApp('/wege?gebiet=12&page=3')
    await screen.findByRole('button', { name: '3' })

    await user.click(screen.getByRole('radio', { name: 'English' }))

    expect(await screen.findByRole('radiogroup', { name: 'Language' })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'English' })).toBeChecked()
    expect(screen.getByRole('link', { name: 'Areas & routes' })).toHaveAttribute('aria-current', 'page')
    expect(currentUrl(history)).toBe('/wege?gebiet=12&page=3')
    expect(screen.getByRole('button', { name: '3' })).toHaveAttribute('aria-current', 'page')
    expect(document.documentElement.lang).toBe('en')
    expect(localStorage.getItem(STORAGE_KEY)).toBe('en')
  })

  it('keeps the chosen language across navigation and inline detail view', async () => {
    wegeApi()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen')
    await user.click(await screen.findByRole('radio', { name: 'English' }))
    await user.click(screen.getByRole('link', { name: 'Areas & routes' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege'))
    await user.click(await screen.findByRole('radio', { name: 'List' }))
    await user.click(await screen.findByText('Alter Weg'))
    await screen.findByRole('complementary', { name: 'Alter Weg' })
    expect(screen.getByRole('link', { name: 'Areas & routes' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('button', { name: 'Close' })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
  })
})
