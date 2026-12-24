import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { RouterProvider, type RouterHistory } from '@tanstack/react-router'
import { useState } from 'react'
import type { Lang } from './i18n/lang.ts'
import { LocaleProvider } from './i18n/LocaleProvider.tsx'
import { createAppRouter } from './router.tsx'

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { staleTime: 30_000, retry: 1, refetchOnWindowFocus: false },
    },
  })
}

export function App({ queryClient, history, lang }: { queryClient: QueryClient; history?: RouterHistory; lang?: Lang }) {
  const [router] = useState(() => createAppRouter(queryClient, history))
  return (
    <LocaleProvider initialLang={lang}>
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </LocaleProvider>
  )
}
