import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { useGebiete, useGrades, useWege } from '../api/queries.ts'
import type { WegListItem } from '../api/types.ts'
import { Grade, TagList } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { usePanelParam } from '../components/DetailPanel.tsx'
import { FilterBar, PrimaryButton, SearchField, SelectField } from '../components/FilterBar.tsx'
import { Paginator } from '../components/Paginator.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { orDash } from '../domain/format.ts'
import type { WegeSearch } from '../domain/search.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { wegeRoute } from '../router.tsx'
import { WegDetailPanel } from './WegDetailPanel.tsx'

const PAGE_SIZE = 50

type WegeFilter = Pick<WegeSearch, 'gebiet' | 'grdmin' | 'grdmax' | 'q'>

function WegeFilters({ initial, onApply }: { initial: WegeFilter; onApply: (filter: WegeFilter) => void }) {
  const { t } = useI18n()
  const [filter, setFilter] = useState(initial)
  const gebiete = useGebiete()
  const grades = useGrades()
  const gradeOptions = (grades.data ?? []).filter((g) => g.GRDX > 0).map((g) => ({ value: g.GRDX, label: g.GRDR ?? String(g.GRDX) }))
  const apply = () => onApply({ ...filter, q: filter.q?.trim() || undefined })

  return (
    <FilterBar>
      <SelectField
        label={t('filter.gebiet')}
        allLabel={t('filter.allGebiete')}
        options={(gebiete.data ?? []).map((g) => ({ value: g.ID, label: g.GEBIET }))}
        value={filter.gebiet}
        onChange={(gebiet) => setFilter((f) => ({ ...f, gebiet }))}
      />
      <SelectField
        label={t('filter.gradeFrom')}
        allLabel="–"
        options={gradeOptions}
        value={filter.grdmin}
        onChange={(grdmin) => setFilter((f) => ({ ...f, grdmin }))}
      />
      <SelectField
        label={t('filter.gradeTo')}
        allLabel="–"
        options={gradeOptions}
        value={filter.grdmax}
        onChange={(grdmax) => setFilter((f) => ({ ...f, grdmax }))}
      />
      <SearchField
        label={t('filter.search')}
        placeholder={t('wege.searchPlaceholder')}
        value={filter.q ?? ''}
        onChange={(q) => setFilter((f) => ({ ...f, q }))}
        onSubmit={apply}
      />
      <PrimaryButton onPress={apply}>{t('filter.apply')}</PrimaryButton>
    </FilterBar>
  )
}

export function WegeView() {
  const { t } = useI18n()
  const search = wegeRoute.useSearch()
  const navigate = useNavigate({ from: wegeRoute.fullPath })
  const panel = usePanelParam('weg')
  const page = search.page ?? 1
  const wege = useWege({
    page,
    page_size: PAGE_SIZE,
    gebiet_id: search.gebiet,
    grdx_min: search.grdmin,
    grdx_max: search.grdmax,
    search: search.q,
  })
  const filter: WegeFilter = { gebiet: search.gebiet, grdmin: search.grdmin, grdmax: search.grdmax, q: search.q }

  return (
    <>
      <WegeFilters
        key={JSON.stringify(filter)}
        initial={filter}
        onApply={(next) => void navigate({ search: { ...next, page: undefined } })}
      />

      <QueryView query={wege}>
        {(data) => (
          <>
            <DataTable<WegListItem>
              label={t('wege.table')}
              rows={data.items}
              rowKey={(w) => w.ID}
              onRowClick={(w) => panel.open(w.ID)}
              columns={[
                { header: t('col.gebiet'), cell: (w) => orDash(w.GEBIET), className: 'text-dim' },
                { header: t('col.gipfel'), cell: (w) => orDash(w.GIPFEL) },
                { header: t('col.weg'), cell: (w) => <strong>{orDash(w.WEG)}</strong> },
                { header: t('col.grad'), cell: (w) => <Grade grdx={w.GRDX} text={w.GRAD_TEXT} /> },
                { header: t('col.charakter'), cell: (w) => <TagList list={w.CHARAKTER} /> },
                { header: t('col.sicherung'), cell: (w) => <TagList list={w.SICHERUNG} /> },
                { header: t('col.begehungenShort'), cell: (w) => w.N_BEGEHUNGEN },
              ]}
            />
            <Paginator
              total={data.total}
              page={data.page}
              pageSize={data.page_size}
              onPage={(p) => void navigate({ search: (prev) => ({ ...prev, page: p === 1 ? undefined : p }) })}
            />
          </>
        )}
      </QueryView>

      {panel.id !== undefined ? <WegDetailPanel id={panel.id} onClose={panel.close} /> : null}
    </>
  )
}
