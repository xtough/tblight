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
  formatNodeKey,
  optInt,
  parseBegehungenSearch,
  parseGebieteSearch,
  parseGebietSearch,
  parsePersonenSearch,
  parseWegeSearch,
} from './domain/search.ts'
import { useI18n } from './i18n/LocaleProvider.tsx'
import { BegehungenView } from './views/BegehungenView.tsx'
import { DatenbankView } from './views/DatenbankView.tsx'
import { PersonenView } from './views/PersonenView.tsx'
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
    throw redirect({ to: '/wege', replace: true })
  },
})

export const gebieteRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/gebiete',
  validateSearch: parseGebieteSearch,
  beforeLoad: ({ search }) => {
    throw redirect({
      to: '/wege',
      search: { region: search.region, q: search.q },
      replace: true,
    })
  },
})

export const gebietRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/gebiete/$gebietId',
  params: {
    parse: ({ gebietId }) => ({ gebietId: optInt(gebietId) ?? 0 }),
    stringify: ({ gebietId }) => ({ gebietId: String(gebietId) }),
  },
  validateSearch: parseGebietSearch,
  beforeLoad: ({ params, search }) => {
    const gebiet = params.gebietId > 0 ? params.gebietId : undefined
    const sel =
      search.weg !== undefined
        ? formatNodeKey('weg', search.weg)
        : search.gipfel !== undefined
          ? formatNodeKey('gipfel', search.gipfel)
          : gebiet !== undefined
            ? formatNodeKey('gebiet', gebiet)
            : undefined
    throw redirect({
      to: '/wege',
      search: { gebiet, sel },
      replace: true,
    })
  },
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
  beforeLoad: ({ search }) => {
    if (search.jahr !== undefined && search.view !== 'list' && search.page === undefined) {
      throw redirect({
        to: '/begehungen/$year',
        params: { year: String(search.jahr) },
        search: {
          person: search.person,
          all: search.all,
          beg: search.beg,
        },
        replace: true,
      })
    }
  },
  component: BegehungenView,
})

export const begehungenYearRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/begehungen/$year',
  validateSearch: parseBegehungenSearch,
  component: BegehungenView,
})

export const begehungenMonthRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/begehungen/$year/$month',
  validateSearch: parseBegehungenSearch,
  component: BegehungenView,
})

export const begehungenDayRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/begehungen/$year/$month/$day',
  validateSearch: parseBegehungenSearch,
  component: BegehungenView,
})

export const personenRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/personen',
  validateSearch: parsePersonenSearch,
  component: PersonenView,
})

export const statistikRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/statistik',
  // Code-split: keeps Chart.js out of the initial bundle.
  component: lazyRouteComponent(() => import('./views/StatistikView.tsx'), 'StatistikView'),
})

export const datenbankRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/datenbank',
  component: DatenbankView,
})

export const routeTree = rootRoute.addChildren([
  indexRoute,
  gebieteRoute,
  gebietRoute,
  wegeRoute,
  begehungenRoute,
  begehungenYearRoute,
  begehungenMonthRoute,
  begehungenDayRoute,
  personenRoute,
  statistikRoute,
  datenbankRoute,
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
