import { screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

const api = () =>
  mockApi({
    '/owner': fx.owner,
    '/laender': fx.laender,
    '/regionen': fx.regionen,
    '/gebiete': fx.gebiete,
    '/gebiete/12': fx.gebietDetail,
    '/gipfel/88': fx.gipfelDetail,
    '/wege/7': fx.wegDetail,
    '/wege/tree': fx.wegTree,
    '/grade_lookup': fx.grades,
  })

describe('Legacy /gebiete redirects to unified /wege explorer', () => {
  it('redirects / to /wege', async () => {
    api()
    const { history } = renderApp('/')
    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(currentUrl(history)).toBe('/wege')
  })

  it('redirects /gebiete with region and search query to /wege', async () => {
    api()
    const { history } = renderApp('/gebiete?region=1&q=Schramm')
    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    await waitFor(() => expect(currentUrl(history)).toBe('/wege?region=1&q=Schramm'))
    expect(screen.getByRole('button', { name: /Region$/ })).toHaveTextContent('Sächsische Schweiz')
    expect(screen.getByRole('searchbox', { name: 'Suche' })).toHaveValue('Schramm')
  })

  it('redirects /gebiete/12 to /wege with gebiet=12 selected', async () => {
    api()
    const { history } = renderApp('/gebiete/12')
    const pane = await screen.findByRole('complementary', { name: 'Schrammsteine' })
    expect(pane).toHaveTextContent('Sandstein')
    expect(currentUrl(history)).toBe('/wege?gebiet=12&sel=gebiet%3A12')
  })

  it('redirects /gebiete/12?gipfel=88 to /wege with summit 88 selected', async () => {
    api()
    const { history } = renderApp('/gebiete/12?gipfel=88')
    const pane = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    await within(pane).findByText('Alter Weg')
    expect(pane).toHaveTextContent('410 m Höhe')
    expect(pane).toHaveTextContent('Aussichtsreich')
    expect(currentUrl(history)).toBe('/wege?gebiet=12&sel=gipfel%3A88')
  })

  it('redirects /gebiete/12?weg=7 to /wege with route 7 selected', async () => {
    api()
    const { history } = renderApp('/gebiete/12?weg=7')
    const pane = await screen.findByRole('complementary', { name: 'Alter Weg' })
    await within(pane).findByText('Durch den Kamin zum Gipfel.')
    expect(currentUrl(history)).toBe('/wege?gebiet=12&sel=weg%3A7')
  })
})
