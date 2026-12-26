import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'
import { yearOptions } from './BegehungenView.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function api() {
  return mockApi({
    '/personen': fx.personen,
    '/begehungen': fx.page(fx.begehungList),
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

describe('Begehungen view', () => {
  it('lists ascents with date, route, grade, style and partners', async () => {
    api()
    renderApp('/begehungen')
    const table = await screen.findByRole('table', { name: 'Begehungen' })
    const row = within(table).getByText('Alter Weg').closest('tr')!
    expect(row).toHaveTextContent('2024-05-17')
    expect(within(row).getByText('af')).toHaveClass('tag')
    expect(row).toHaveTextContent('Erika Berg,Max Muster')
    expect(within(row).queryByText('Versuch')).toBeNull()
    const second = within(table).getByText('Westkante').closest('tr')!
    expect(second).toHaveTextContent('–')
  })

  it('Owner attempts are listed and marked', async () => {
    api()
    renderApp('/begehungen')
    const table = await screen.findByRole('table', { name: 'Begehungen' })
    const attempt = within(table).getByText('Westkante').closest('tr')!
    expect(within(attempt).getByText('Versuch')).toHaveClass('tag')
  })

  it('Filter ascents by person and year', async () => {
    const spy = api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen')
    await screen.findByRole('table', { name: 'Begehungen' })

    await user.click(screen.getByRole('button', { name: /Person$/ }))
    // Each person shows their successful ascents shared with the owner
    expect(await screen.findByRole('option', { name: 'Erika Berg (400)' })).toBeInTheDocument()
    await user.click(await screen.findByRole('option', { name: 'Max Muster (2987)' }))
    await user.click(screen.getByRole('button', { name: /Jahr$/ }))
    await user.click(await screen.findByRole('option', { name: '2024' }))
    await user.click(screen.getByRole('button', { name: 'Filtern' }))

    await waitFor(() => expect(currentUrl(history)).toBe('/begehungen?person=83&jahr=2024&view=list'))
    await waitFor(() => {
      const last = spy.mock.calls
        .map(([input]) => new URL(String(input), 'http://localhost'))
        .filter((u) => u.pathname === '/api/begehungen')
        .at(-1)!
      expect(last.searchParams.get('person_id')).toBe('83')
      expect(last.searchParams.get('year')).toBe('2024')
    })
  })

  it('Ascent detail shows rope team', async () => {
    api()
    const user = userEvent.setup()
    const { history } = renderApp('/begehungen')
    await user.click(await screen.findByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('Seilschaft')
    expect(currentUrl(history)).toBe('/begehungen?beg=501')
    expect(within(dialog).getByRole('heading', { name: '2024-05-17' })).toBeInTheDocument()
    expect(dialog).toHaveTextContent('Alter Weg · Schrammtorwächter · Schrammsteine')
    expect(dialog).toHaveTextContent('Sächsische Schweiz')
    expect(dialog).toHaveTextContent('Schönes Wetter')

    const team = within(dialog).getByRole('table', { name: 'Seilschaft' })
    const lead = within(team).getByText('Max Muster', { exact: false }).closest('tr')!
    expect(lead).toHaveTextContent('Vorstieg')
    expect(lead).toHaveTextContent('af')
    expect(within(lead).getByText('IV')).toHaveClass('grade')
    const second = within(team).getByText('Erika Berg', { exact: false }).closest('tr')!
    expect(within(second).getByText('Riki')).toHaveClass('tag')
    expect(second).toHaveTextContent('Nachstieg')
  })

  it('shows filters, attempt marker and rope team in English, keeping database content', async () => {
    api()
    const user = userEvent.setup()
    renderApp('/begehungen', { lang: 'en' })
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
    expect(screen.getByRole('button', { name: /Person$/ })).toHaveTextContent('All people')
    expect(screen.getByRole('button', { name: /Year$/ })).toHaveTextContent('All years')
    expect(screen.getByRole('button', { name: 'Filter' })).toBeInTheDocument()

    await user.click(within(table).getByText('Alter Weg'))
    const dialog = await screen.findByRole('dialog')
    const team = await within(dialog).findByRole('table', { name: 'Rope team' })
    expect(within(team).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Person', 'Role', 'Style', 'Grade'])
    expect(within(team).getByText('Max Muster', { exact: false }).closest('tr')).toHaveTextContent('Vorstieg')
    expect(within(dialog).getByRole('heading', { name: 'Note' })).toBeInTheDocument()
    expect(dialog).toHaveTextContent('Schönes Wetter')
    expect(dialog).toHaveTextContent('Region')
  })
})
