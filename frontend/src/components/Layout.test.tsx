import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Layout and NavTabs', () => {
  it('marks the tab of the current route as active', async () => {
    mockApi({})
    renderApp('/wege')
    const tab = await screen.findByRole('link', { name: 'Wege' })
    expect(tab).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: 'Statistik' })).not.toHaveAttribute('aria-current')
  })

  it('keeps the area tab active while drilling down', async () => {
    mockApi({})
    renderApp('/gebiete/12')
    expect(await screen.findByRole('link', { name: 'Gebiete & Gipfel' })).toHaveAttribute('aria-current', 'page')
  })

  it('creates history entries for tab navigation; back returns to the previous tab', async () => {
    mockApi({})
    const user = userEvent.setup()
    const { history } = renderApp('/gebiete')
    await user.click(await screen.findByRole('link', { name: 'Wege' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/wege'))
    await user.click(screen.getByRole('link', { name: 'Statistik' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/statistik'))

    history.back()
    await waitFor(() => expect(screen.getByRole('link', { name: 'Wege' })).toHaveAttribute('aria-current', 'page'))
    expect(currentUrl(history)).toBe('/wege')
  })

  it('shows the header and navigation in English', async () => {
    mockApi({})
    renderApp('/wege', { lang: 'en' })
    const nav = await screen.findByRole('navigation', { name: 'Main navigation' })
    expect(within(nav).getAllByRole('link').map((link) => link.textContent)).toEqual([
      'Areas & summits',
      'Routes',
      'Ascents',
      'Statistics',
    ])
    expect(within(nav).getByRole('link', { name: 'Routes' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Tourenbuch 6 Climbing logbook')
  })
})
