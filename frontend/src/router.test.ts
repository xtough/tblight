import { createMemoryHistory } from '@tanstack/react-router'
import { describe, expect, it } from 'vitest'
import { createAppRouter } from './router.tsx'
import { testQueryClient } from './test/render.tsx'

async function load(url: string) {
  const router = createAppRouter(testQueryClient(), createMemoryHistory({ initialEntries: [url] }))
  await router.load()
  return router
}

const validatedSearch = (router: Awaited<ReturnType<typeof load>>) => router.state.matches.at(-1)?.search

describe('route tree', () => {
  it('redirects / to /wege', async () => {
    const router = await load('/')
    expect(router.state.location.pathname).toBe('/wege')
  })

  it('redirects legacy /gebiete and /gebiete/:id routes to /wege', async () => {
    const overview = await load('/gebiete?region=4&q=Schramm')
    expect(overview.state.location.pathname).toBe('/wege')
    expect(validatedSearch(overview)).toEqual({ region: 4, q: 'Schramm' })

    const area = await load('/gebiete/12')
    expect(area.state.location.pathname).toBe('/wege')
    expect(validatedSearch(area)).toEqual({ gebiet: 12, sel: 'gebiet:12' })

    const summit = await load('/gebiete/12?gipfel=88')
    expect(summit.state.location.pathname).toBe('/wege')
    expect(validatedSearch(summit)).toEqual({ gebiet: 12, sel: 'gipfel:88' })

    const route = await load('/gebiete/12?weg=7')
    expect(route.state.location.pathname).toBe('/wege')
    expect(validatedSearch(route)).toEqual({ gebiet: 12, sel: 'weg:7' })
  })

  it('parses and re-serializes typed search params (round trip, normalizing legacy weg)', async () => {
    const router = await load('/wege?gebiet=12&grdmin=3&grdmax=9&q=Alter%20Weg&mine=1&page=3&weg=7')
    const search = validatedSearch(router) ?? {}
    expect(search).toEqual({ gebiet: 12, grdmin: 3, grdmax: 9, q: 'Alter Weg', mine: 1, page: 3, sel: 'weg:7' })
    const rebuilt = router.buildLocation({ to: '/wege', search })
    const again = await load(rebuilt.href)
    expect(validatedSearch(again)).toEqual(search)
  })

  it('drops invalid values instead of failing', async () => {
    const router = await load('/begehungen?person=abc&jahr=-1&page=0&beg=5')
    expect(validatedSearch(router)).toEqual({ beg: 5 })
  })

  it('omits defaults from the URL', async () => {
    const router = await load('/wege?page=1')
    expect(validatedSearch(router)).toEqual({})
    expect(router.buildLocation({ to: '/wege', search: {} }).href).toBe('/wege')
  })

  it('matches temporal /begehungen path routes and redirects legacy ?jahr= links', async () => {
    const year = await load('/begehungen/2024?person=5&all=1')
    expect(year.state.location.pathname).toBe('/begehungen/2024')
    expect(year.state.matches.at(-1)?.params).toEqual({ year: '2024' })
    expect(validatedSearch(year)).toEqual({ person: 5, all: 1 })

    const month = await load('/begehungen/2024/05')
    expect(month.state.matches.at(-1)?.params).toEqual({ year: '2024', month: '05' })

    const day = await load('/begehungen/2024/05/17?beg=501')
    expect(day.state.matches.at(-1)?.params).toEqual({ year: '2024', month: '05', day: '17' })
    expect(validatedSearch(day)).toEqual({ beg: 501 })

    // Legacy ?jahr= without view=list redirects to /begehungen/$year
    const legacy = await load('/begehungen?jahr=2024&person=5')
    expect(legacy.state.location.pathname).toBe('/begehungen/2024')
    expect(validatedSearch(legacy)).toEqual({ person: 5 })

    // Explicit list mode preserves ?view=list&jahr=2024
    const list = await load('/begehungen?view=list&jahr=2024')
    expect(list.state.location.pathname).toBe('/begehungen')
    expect(validatedSearch(list)).toEqual({ view: 'list', jahr: 2024 })
  })

  it('matches /personen route and round-trips typed search params', async () => {
    const router = await load('/personen?q=Berg&partners=1&sort=recent&person=5&beg=501')
    expect(router.state.location.pathname).toBe('/personen')
    expect(validatedSearch(router)).toEqual({ q: 'Berg', partners: 1, sort: 'recent', person: 5, beg: 501 })

    const clean = await load('/personen?sort=name&partners=0&person=abc')
    expect(validatedSearch(clean)).toEqual({})
  })
})
