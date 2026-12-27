import { createMemoryHistory } from '@tanstack/react-router'
import { render, screen } from '@testing-library/react'
import { vi } from 'vitest'
import { App } from '../App.tsx'
import type { Lang } from '../i18n/lang.ts'
import { QueryClient } from '@tanstack/react-query'

export type ApiHandler = unknown | ((url: URL) => unknown)

export function requestUrl(input: RequestInfo | URL): URL {
  return new URL(input instanceof Request ? input.url : String(input), 'http://localhost')
}

/** Stub `fetch` for `/api/*`: handlers are keyed by pathname; unknown paths return 404. */
export function mockApi(handlers: Record<string, ApiHandler>) {
  const fetchSpy = vi.fn<typeof fetch>(async (input) => {
    const url = requestUrl(input)
    const key = url.pathname.replace(/^\/api/, '')
    if (!(key in handlers)) {
      return new Response(JSON.stringify({ detail: 'Not Found' }), { status: 404 })
    }
    const handler = handlers[key]
    const body = typeof handler === 'function' ? (handler as (u: URL) => unknown)(url) : handler
    if (body instanceof Response) return body
    return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fetchSpy)
  return fetchSpy
}

export function testQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
}

/** Render the full app at the given URL with an in-memory history, in German unless `lang` is given. */
export function renderApp(url: string, { lang = 'de' }: { lang?: Lang } = {}) {
  const history = createMemoryHistory({ initialEntries: [url] })
  const queryClient = testQueryClient()
  const utils = render(<App queryClient={queryClient} history={history} lang={lang} />)
  return { ...utils, history, queryClient, screen }
}

export function currentUrl(history: { location: { pathname: string; search: string } }) {
  return `${history.location.pathname}${history.location.search}`
}
