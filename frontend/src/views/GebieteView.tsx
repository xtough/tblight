import { useNavigate } from '@tanstack/react-router'
import { useGebiete, useRegionen } from '../api/queries.ts'
import type { Gebiet } from '../api/types.ts'
import { FilterBar, SearchField, SelectField } from '../components/FilterBar.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { orDash } from '../domain/format.ts'
import type { GebieteSearch } from '../domain/search.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { gebieteRoute } from '../router.tsx'
import styles from './GebieteView.module.css'

export function filterGebiete(gebiete: Gebiet[], { region, q }: GebieteSearch): Gebiet[] {
  const needle = q?.toLowerCase()
  return gebiete.filter(
    (g) => (region === undefined || g.REGION_ID === region) && (!needle || g.GEBIET.toLowerCase().includes(needle)),
  )
}

export function GebieteView() {
  const { t, tn } = useI18n()
  const search = gebieteRoute.useSearch()
  const navigate = useNavigate({ from: gebieteRoute.fullPath })
  const regionen = useRegionen()
  const gebiete = useGebiete()

  const setSearch = (patch: Partial<GebieteSearch>) =>
    void navigate({ search: (prev) => ({ ...prev, ...patch }), replace: true })

  return (
    <>
      <FilterBar>
        <SelectField
          label={t('filter.region')}
          allLabel={t('filter.allRegions')}
          options={(regionen.data ?? []).map((r) => ({ value: r.ID, label: r.REGION }))}
          value={search.region}
          onChange={(region) => setSearch({ region })}
        />
        <SearchField
          label={t('filter.search')}
          placeholder={t('gebiete.searchPlaceholder')}
          value={search.q ?? ''}
          onChange={(q) => setSearch({ q: q.trim() === '' ? undefined : q })}
        />
      </FilterBar>

      <QueryView query={gebiete}>
        {(all) => {
          const filtered = filterGebiete(all, search)
          if (!filtered.length) return <Empty>{t('gebiete.empty')}</Empty>
          return (
            <div className={styles.grid}>
              {filtered.map((g) => (
                <button
                  key={g.ID}
                  type="button"
                  className={styles.card}
                  onClick={() => void navigate({ to: '/gebiete/$gebietId', params: { gebietId: g.ID }, search: {} })}
                >
                  <span className={styles.name}>{g.GEBIET}</span>
                  <span className={styles.meta}>
                    {orDash(g.REGION)} &nbsp;·&nbsp; {tn('count.gipfel', g.N_GIPFEL)} &nbsp;·&nbsp; {tn('count.wege', g.N_WEGE)}
                  </span>
                </button>
              ))}
            </div>
          )
        }}
      </QueryView>
    </>
  )
}
