import type { QueryClient } from '@tanstack/react-query'
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  lazyRouteComponent,
  redirect,
  type RouterHistory,
} from '@tanstack/react-router'
import { Layout } from './components/Layout.tsx'
import { Empty } from './components/StateViews.tsx'
import {
  optInt,
  parseBegehungenSearch,
  parseGebieteSearch,
  parseGebietSearch,
  parseWegeSearch,
} from './domain/search.ts'
import { useI18n } from './i18n/LocaleProvider.tsx'
import { BegehungenView } from './views/BegehungenView.tsx'
import { GebieteView } from './views/GebieteView.tsx'
import { GipfelListView } from './views/GipfelListView.tsx'
import { WegeView } from './views/WegeView.tsx'

export interface RouterContext {
  queryClient: QueryClient
}

function NotFound() {
  const { t } = useI18n()
  return <Empty>{t('state.pageNotFound')}</Empty>
}

const rootRoute = createRootRouteWithContext<RouterContext>()({
  component: Layout,
  notFoundComponent: NotFound,
})

const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  beforeLoad: () => {
    throw redirect({ to: '/gebiete', replace: true })
  },
})

export const gebieteRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/gebiete',
  validateSearch: parseGebieteSearch,
  component: GebieteView,
})

export const gebietRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/gebiete/$gebietId',
  params: {
    parse: ({ gebietId }) => ({ gebietId: optInt(gebietId) ?? 0 }),
    stringify: ({ gebietId }) => ({ gebietId: String(gebietId) }),
  },
  validateSearch: parseGebietSearch,
  component: GipfelListView,
})

export const wegeRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/wege',
  validateSearch: parseWegeSearch,
  component: WegeView,
})

export const begehungenRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/begehungen',
  validateSearch: parseBegehungenSearch,
  component: BegehungenView,
})

export const statistikRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/statistik',
  // Code-split: keeps Chart.js out of the initial bundle.
  component: lazyRouteComponent(() => import('./views/StatistikView.tsx'), 'StatistikView'),
})

export const routeTree = rootRoute.addChildren([
  indexRoute,
  gebieteRoute,
  gebietRoute,
  wegeRoute,
  begehungenRoute,
  statistikRoute,
])

export function createAppRouter(queryClient: QueryClient, history?: RouterHistory) {
  return createRouter({
    routeTree,
    context: { queryClient },
    history,
    scrollRestoration: true,
  })
}

declare module '@tanstack/react-router' {
  interface Register {
    router: ReturnType<typeof createAppRouter>
  }
}
