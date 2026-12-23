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
  it('redirects / to /gebiete', async () => {
    const router = await load('/')
    expect(router.state.location.pathname).toBe('/gebiete')
  })

  it('parses and re-serializes typed search params (round trip)', async () => {
    const router = await load('/wege?gebiet=12&grdmin=3&grdmax=9&q=Alter%20Weg&page=3&weg=7')
    const search = validatedSearch(router) ?? {}
    expect(search).toEqual({ gebiet: 12, grdmin: 3, grdmax: 9, q: 'Alter Weg', page: 3, weg: 7 })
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

  it('parses the area id path param', async () => {
    const router = await load('/gebiete/12?gipfel=88')
    const match = router.state.matches.at(-1)
    expect(match?.params).toEqual({ gebietId: 12 })
    expect(validatedSearch(router)).toEqual({ gipfel: 88 })
  })
})
