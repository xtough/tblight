import { useNavigate, useParams, useSearch } from '@tanstack/react-router'
import { useState } from 'react'
import { useBegehungen, usePersonen } from '../api/queries.ts'
import type { BegehungListItem } from '../api/types.ts'
import { Grade } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { usePanelParam } from '../components/DetailPanel.tsx'
import { FilterBar, PrimaryButton, SelectField } from '../components/FilterBar.tsx'
import { Paginator } from '../components/Paginator.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { orDash, personName } from '../domain/format.ts'
import type { BegehungenSearch } from '../domain/search.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { BegehungDetailPanel } from './BegehungDetailPanel.tsx'

const PAGE_SIZE = 50
const FIRST_YEAR = 1900

type BegehungenFilter = Pick<BegehungenSearch, 'person' | 'jahr'>

export function yearOptions(currentYear: number) {
  const years = []
  for (let y = currentYear; y >= FIRST_YEAR; y--) years.push({ value: y, label: String(y) })
  return years
}

const YEAR_OPTIONS = yearOptions(new Date().getFullYear())

function BegehungenFilters({ initial, onApply }: { initial: BegehungenFilter; onApply: (f: BegehungenFilter) => void }) {
  const { t } = useI18n()
  const [filter, setFilter] = useState(initial)
  const personen = usePersonen()

  return (
    <FilterBar>
      <SelectField
        label={t('filter.person')}
        allLabel={t('filter.allPersonen')}
        options={(personen.data ?? []).map((p) => ({
          value: p.ID,
          label: `${personName(p.VORNAME, p.NAME)} (${p.N_BEGEHUNGEN})`,
        }))}
        value={filter.person}
        onChange={(person) => setFilter((f) => ({ ...f, person }))}
      />
      <SelectField
        label={t('filter.jahr')}
        allLabel={t('filter.allJahre')}
        options={YEAR_OPTIONS}
        value={filter.jahr}
        onChange={(jahr) => setFilter((f) => ({ ...f, jahr }))}
      />
      <PrimaryButton onPress={() => onApply(filter)}>{t('filter.apply')}</PrimaryButton>
    </FilterBar>
  )
}

export function BegehungenView() {
  const { t } = useI18n()
  const search = useSearch({ strict: false }) as BegehungenSearch
  const params = useParams({ strict: false }) as { year?: string }
  const navigate = useNavigate()
  const panel = usePanelParam('beg')
  const activeYear = search.jahr ?? (params.year ? Number(params.year) || undefined : undefined)
  const begehungen = useBegehungen({
    page: search.page ?? 1,
    page_size: PAGE_SIZE,
    person_id: search.person,
    year: activeYear,
  })
  const filter: BegehungenFilter = { person: search.person, jahr: activeYear }

  return (
    <>
      <BegehungenFilters
        key={JSON.stringify(filter)}
        initial={filter}
        onApply={(next) => void navigate({ to: '/begehungen', search: { ...next, view: 'list', page: undefined } })}
      />

      <QueryView query={begehungen}>
        {(data) => (
          <>
            <DataTable<BegehungListItem>
              label={t('begehungen.table')}
              rows={data.items}
              rowKey={(b) => b.ID}
              onRowClick={(b) => panel.open(b.ID)}
              columns={[
                { header: t('col.datum'), cell: (b) => orDash(b.DATUM), className: 'nowrap' },
                { header: t('col.gebiet'), cell: (b) => orDash(b.GEBIET), className: 'text-dim' },
                { header: t('col.gipfel'), cell: (b) => orDash(b.GIPFEL) },
                { header: t('col.weg'), cell: (b) => <strong>{orDash(b.WEG)}</strong> },
                { header: t('col.grad'), cell: (b) => <Grade grdx={b.GRDX} text={b.GRAD_TEXT} /> },
                {
                  header: t('col.stil'),
                  cell: (b) =>
                    b.STIL || b.VERSUCH ? (
                      <>
                        {b.STIL ? <span className="tag">{b.STIL}</span> : null}
                        {b.VERSUCH ? <span className="tag">{t('begehung.attempt')}</span> : null}
                      </>
                    ) : (
                      '–'
                    ),
                },
                { header: t('col.partner'), cell: (b) => orDash(b.PARTNER) },
              ]}
            />
            <Paginator
              total={data.total}
              page={data.page}
              pageSize={data.page_size}
              onPage={(p) =>
                void navigate({
                  to: '/begehungen',
                  search: (prev) => ({ ...prev, view: 'list', page: p === 1 ? undefined : p }),
                })
              }
            />
          </>
        )}
      </QueryView>

      {panel.id !== undefined ? <BegehungDetailPanel id={panel.id} onClose={panel.close} /> : null}
    </>
  )
}
