import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useWege } from './queries.ts'

function setup() {
  const fetchSpy = vi.fn<typeof fetch>(async () =>
    new Response(JSON.stringify({ total: 0, page: 1, page_size: 50, items: [] }), { status: 200 }),
  )
  vi.stubGlobal('fetch', fetchSpy)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { fetchSpy, wrapper }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('query hooks', () => {
  it('reuses cached data for equal params', async () => {
    const { fetchSpy, wrapper } = setup()
    const first = renderHook(() => useWege({ page: 1, gebiet_id: 3 }), { wrapper })
    await waitFor(() => expect(first.result.current.isSuccess).toBe(true))
    const second = renderHook(() => useWege({ gebiet_id: 3, page: 1 }), { wrapper })
    await waitFor(() => expect(second.result.current.isSuccess).toBe(true))
    expect(fetchSpy).toHaveBeenCalledTimes(1)
  })

  it('requests again for different params', async () => {
    const { fetchSpy, wrapper } = setup()
    const { result, rerender } = renderHook(({ page }) => useWege({ page }), {
      wrapper,
      initialProps: { page: 1 },
    })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    rerender({ page: 2 })
    await waitFor(() => expect(fetchSpy).toHaveBeenCalledTimes(2))
  })
})
