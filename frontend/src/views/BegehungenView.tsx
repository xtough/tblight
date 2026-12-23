import { useNavigate } from '@tanstack/react-router'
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
import { begehungenRoute } from '../router.tsx'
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
  const [filter, setFilter] = useState(initial)
  const personen = usePersonen()

  return (
    <FilterBar>
      <SelectField
        label="Person"
        allLabel="Alle Personen"
        options={(personen.data ?? []).map((p) => ({
          value: p.ID,
          label: `${personName(p.VORNAME, p.NAME)} (${p.N_BEGEHUNGEN})`,
        }))}
        value={filter.person}
        onChange={(person) => setFilter((f) => ({ ...f, person }))}
      />
      <SelectField
        label="Jahr"
        allLabel="Alle Jahre"
        options={YEAR_OPTIONS}
        value={filter.jahr}
        onChange={(jahr) => setFilter((f) => ({ ...f, jahr }))}
      />
      <PrimaryButton onPress={() => onApply(filter)}>Filtern</PrimaryButton>
    </FilterBar>
  )
}

export function BegehungenView() {
  const search = begehungenRoute.useSearch()
  const navigate = useNavigate({ from: begehungenRoute.fullPath })
  const panel = usePanelParam('beg')
  const begehungen = useBegehungen({
    page: search.page ?? 1,
    page_size: PAGE_SIZE,
    person_id: search.person,
    year: search.jahr,
  })
  const filter: BegehungenFilter = { person: search.person, jahr: search.jahr }

  return (
    <>
      <BegehungenFilters
        key={JSON.stringify(filter)}
        initial={filter}
        onApply={(next) => void navigate({ search: { ...next, page: undefined } })}
      />

      <QueryView query={begehungen}>
        {(data) => (
          <>
            <DataTable<BegehungListItem>
              label="Begehungen"
              rows={data.items}
              rowKey={(b) => b.ID}
              onRowClick={(b) => panel.open(b.ID)}
              columns={[
                { header: 'Datum', cell: (b) => orDash(b.DATUM), className: 'nowrap' },
                { header: 'Gebiet', cell: (b) => orDash(b.GEBIET), className: 'text-dim' },
                { header: 'Gipfel', cell: (b) => orDash(b.GIPFEL) },
                { header: 'Weg', cell: (b) => <strong>{orDash(b.WEG)}</strong> },
                { header: 'Grad', cell: (b) => <Grade grdx={b.GRDX} text={b.GRAD_TEXT} /> },
                {
                  header: 'Stil',
                  cell: (b) =>
                    b.STIL || b.VERSUCH ? (
                      <>
                        {b.STIL ? <span className="tag">{b.STIL}</span> : null}
                        {b.VERSUCH ? <span className="tag">Versuch</span> : null}
                      </>
                    ) : (
                      '–'
                    ),
                },
                { header: 'Partner', cell: (b) => orDash(b.PARTNER) },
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

      {panel.id !== undefined ? <BegehungDetailPanel id={panel.id} onClose={panel.close} /> : null}
    </>
  )
}
