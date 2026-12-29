import { useNavigate, useParams, useSearch } from '@tanstack/react-router'
import { useState } from 'react'
import { Checkbox, ToggleButton, ToggleButtonGroup } from 'react-aria-components'
import { useBegehungen, useOwner, usePersonen } from '../api/queries.ts'
import type { BegehungListItem, TemporalFilterParams } from '../api/types.ts'
import { MslIndicator, RouteGrade } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { usePanelParam } from '../components/DetailPanel.tsx'
import { FilterBar, PrimaryButton, SelectField } from '../components/FilterBar.tsx'
import breadcrumbStyles from '../components/HierarchyBreadcrumb.module.css'
import { Paginator } from '../components/Paginator.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { orDash, personName } from '../domain/format.ts'
import type { BegehungenSearch, BegehungenViewMode } from '../domain/search.ts'
import {
  buildTemporalBreadcrumb,
  parseTemporalParams,
  temporalAncestorKeys,
  temporalNodeKey,
  temporalPath,
  type TemporalBreadcrumbSegment,
  type TemporalSelection,
} from '../domain/temporal.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { BegehungDetailPanel } from './BegehungDetailPanel.tsx'
import { BegehungenTree } from './BegehungenTree.tsx'
import styles from './BegehungenView.module.css'
import { TemporalDetailPane } from './TemporalDetailPane.tsx'

const PAGE_SIZE = 50
const FIRST_YEAR = 1900

type BegehungenFilter = Pick<BegehungenSearch, 'person' | 'jahr'>

export function yearOptions(currentYear: number) {
  const years = []
  for (let y = currentYear; y >= FIRST_YEAR; y--) years.push({ value: y, label: String(y) })
  return years
}

const YEAR_OPTIONS = yearOptions(new Date().getFullYear())

function TemporalBreadcrumb({
  segments,
  onSelect,
}: {
  segments: TemporalBreadcrumbSegment[]
  onSelect: (seg: TemporalBreadcrumbSegment) => void
}) {
  const { t } = useI18n()
  return (
    <nav className={breadcrumbStyles.breadcrumb} aria-label={t('begehungen.breadcrumb')}>
      <ol className={breadcrumbStyles.list}>
        {segments.map((seg, idx) => (
          <li key={seg.key} className={breadcrumbStyles.item}>
            {idx > 0 ? (
              <span className={breadcrumbStyles.sep} aria-hidden="true">
                ›
              </span>
            ) : null}
            {seg.active ? (
              <strong className={breadcrumbStyles.current} aria-current="page">
                {seg.label}
              </strong>
            ) : (
              <button type="button" className={breadcrumbStyles.link} onClick={() => onSelect(seg)}>
                {seg.label}
              </button>
            )}
          </li>
        ))}
      </ol>
    </nav>
  )
}

function BegehungenFilters({
  initial,
  viewMode,
  onlyMine,
  hasOwner,
  onApply,
  onToggleMine,
  onViewChange,
}: {
  initial: BegehungenFilter
  viewMode: BegehungenViewMode
  onlyMine: boolean
  hasOwner: boolean
  onApply: (f: BegehungenFilter) => void
  onToggleMine: (next: boolean) => void
  onViewChange: (mode: BegehungenViewMode) => void
}) {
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
      {viewMode === 'list' ? (
        <SelectField
          label={t('filter.jahr')}
          allLabel={t('filter.allJahre')}
          options={YEAR_OPTIONS}
          value={filter.jahr}
          onChange={(jahr) => setFilter((f) => ({ ...f, jahr }))}
        />
      ) : null}
      <PrimaryButton onPress={() => onApply(filter)}>{t('filter.apply')}</PrimaryButton>
      {hasOwner ? (
        <Checkbox className={styles.mineToggle} isSelected={onlyMine} onChange={onToggleMine}>
          <span className={styles.mineBox} aria-hidden="true">
            {onlyMine ? '✓' : null}
          </span>
          {t('filter.onlyMine')}
        </Checkbox>
      ) : null}
      <ToggleButtonGroup
        className={styles.viewSwitch}
        aria-label={t('wege.viewMode')}
        selectionMode="single"
        disallowEmptySelection
        selectedKeys={[viewMode]}
        onSelectionChange={(keys) => {
          const [next] = keys
          if (next === 'tree' || next === 'list') onViewChange(next)
        }}
      >
        <ToggleButton id="tree" className={styles.viewButton}>
          {t('wege.viewTree')}
        </ToggleButton>
        <ToggleButton id="list" className={styles.viewButton}>
          {t('wege.viewList')}
        </ToggleButton>
      </ToggleButtonGroup>
    </FilterBar>
  )
}

function BegehungenList({
  personId,
  year,
  onlyMine,
  page,
  onPage,
  onOpenBegehung,
}: {
  personId?: number
  year?: number
  onlyMine: boolean
  page: number
  onPage: (p: number) => void
  onOpenBegehung: (id: number) => void
}) {
  const { t } = useI18n()
  const begehungen = useBegehungen({
    page,
    page_size: PAGE_SIZE,
    person_id: personId,
    year,
    only_mine: onlyMine ? undefined : false,
  })

  return (
    <QueryView query={begehungen}>
      {(data) => (
        <>
          <DataTable<BegehungListItem>
            label={t('begehungen.table')}
            rows={data.items}
            rowKey={(b) => b.ID}
            onRowClick={(b) => onOpenBegehung(b.ID)}
            columns={[
              { header: t('col.datum'), cell: (b) => orDash(b.DATUM), className: 'nowrap' },
              { header: t('col.gebiet'), cell: (b) => orDash(b.GEBIET), className: 'text-dim' },
              { header: t('col.gipfel'), cell: (b) => orDash(b.GIPFEL) },
              {
                header: t('col.weg'),
                cell: (b) => (
                  <>
                    <strong>{orDash(b.WEG)}</strong> <MslIndicator source={b} />
                  </>
                ),
              },
              { header: t('col.grad'), cell: (b) => <RouteGrade grdx={b.GRDX} text={b.GRAD_TEXT} grdo={b.GRDO} /> },
              {
                header: t('col.stil'),
                cell: (b) =>
                  b.STIL || b.VERSUCH || b.EIGENE === false ? (
                    <>
                      {b.STIL ? <span className="tag">{b.STIL}</span> : null}
                      {b.VERSUCH ? <span className="tag">{t('begehung.attempt')}</span> : null}
                      {b.EIGENE === false ? <span className="tag">{t('weg.foreign')}</span> : null}
                    </>
                  ) : (
                    '–'
                  ),
              },
              { header: t('col.partner'), cell: (b) => orDash(b.PARTNER) },
            ]}
          />
          <Paginator total={data.total} page={data.page} pageSize={data.page_size} onPage={onPage} />
        </>
      )}
    </QueryView>
  )
}

export function BegehungenView() {
  const { t, locale } = useI18n()
  const search = useSearch({ strict: false }) as BegehungenSearch
  const params = useParams({ strict: false }) as { year?: string; month?: string; day?: string }
  const navigate = useNavigate()
  const panel = usePanelParam('beg')
  const owner = useOwner()

  const parsedRoute = parseTemporalParams(params)
  const selection = parsedRoute.valid ? parsedRoute.selection : undefined
  const hasPathSelection = params.year !== undefined
  const viewMode: BegehungenViewMode =
    !hasPathSelection && (search.view === 'list' || search.page !== undefined) ? 'list' : 'tree'
  const onlyMine = search.all !== 1
  const hasOwner = Boolean(owner.data?.owner)

  const filter: BegehungenFilter = { person: search.person, jahr: search.jahr }
  const temporalFilters: TemporalFilterParams = {
    person_id: search.person,
    only_mine: onlyMine ? undefined : false,
  }

  const navigateTemporal = (nextSel: TemporalSelection | undefined) => {
    void navigate({
      to: temporalPath(nextSel),
      search: {
        person: search.person,
        all: search.all,
      },
    })
  }

  const selectedKey = selection ? temporalNodeKey(selection) : undefined
  const autoExpandedKeys = temporalAncestorKeys(selection)
  const breadcrumbSegments = buildTemporalBreadcrumb(t('begehungen.allYears'), selection, locale)
  const showDetailPane = viewMode === 'tree' && (selection !== undefined || !parsedRoute.valid)

  return (
    <>
      <BegehungenFilters
        key={`${viewMode}:${JSON.stringify(filter)}`}
        initial={filter}
        viewMode={viewMode}
        onlyMine={onlyMine}
        hasOwner={hasOwner}
        onApply={(next) => {
          if (viewMode === 'list') {
            void navigate({
              to: '/begehungen',
              search: {
                person: next.person,
                jahr: next.jahr,
                all: search.all,
                view: 'list',
                page: undefined,
              },
            })
          } else {
            void navigate({
              to: temporalPath(selection),
              search: {
                person: next.person,
                all: search.all,
              },
            })
          }
        }}
        onToggleMine={(nextOnlyMine) => {
          const nextAll = nextOnlyMine ? undefined : (1 as const)
          if (viewMode === 'list') {
            void navigate({
              to: '/begehungen',
              search: {
                person: search.person,
                jahr: search.jahr,
                all: nextAll,
                view: 'list',
                page: undefined,
              },
            })
          } else {
            void navigate({
              to: temporalPath(selection),
              search: {
                person: search.person,
                all: nextAll,
              },
            })
          }
        }}
        onViewChange={(mode) => {
          if (mode === 'list') {
            void navigate({
              to: '/begehungen',
              search: {
                person: search.person,
                jahr: selection?.year ?? search.jahr,
                all: search.all,
                view: 'list',
                page: undefined,
              },
            })
          } else {
            const targetYear = search.jahr !== undefined ? { level: 'year' as const, year: search.jahr } : undefined
            void navigate({
              to: temporalPath(targetYear),
              search: {
                person: search.person,
                all: search.all,
              },
            })
          }
        }}
      />

      {viewMode === 'tree' ? (
        <TemporalBreadcrumb segments={breadcrumbSegments} onSelect={(seg) => navigateTemporal(seg.selection)} />
      ) : null}

      <div className={showDetailPane ? `${styles.workspace} ${styles.workspaceSplit}` : styles.workspace}>
        <div className={styles.master}>
          {viewMode === 'tree' ? (
            <BegehungenTree
              key={JSON.stringify(temporalFilters)}
              filters={temporalFilters}
              autoExpandedKeys={autoExpandedKeys}
              selectedKey={selectedKey}
              onSelect={navigateTemporal}
            />
          ) : (
            <BegehungenList
              personId={search.person}
              year={search.jahr}
              onlyMine={onlyMine}
              page={search.page ?? 1}
              onPage={(p) =>
                void navigate({
                  to: '/begehungen',
                  search: {
                    person: search.person,
                    jahr: search.jahr,
                    all: search.all,
                    view: 'list',
                    page: p === 1 ? undefined : p,
                  },
                })
              }
              onOpenBegehung={panel.open}
            />
          )}
        </div>

        {showDetailPane ? (
          <TemporalDetailPane
            valid={parsedRoute.valid}
            selection={selection}
            filters={temporalFilters}
            hasOwner={hasOwner}
            onSelect={navigateTemporal}
            onOpenBegehung={panel.open}
            onClose={() => navigateTemporal(undefined)}
          />
        ) : null}
      </div>

      {panel.id !== undefined ? <BegehungDetailPanel key={panel.id} id={panel.id} onClose={panel.close}
        onDeleted={() => { void navigate({ to: '.', replace: true, search: { ...search, beg: undefined } }) }}
        onSaved={(record, previous) => {
          if (selection?.level !== 'day' || record.DATUM === previous.DATUM || !record.DATUM) return
          const [year, month, day] = record.DATUM.split('-').map(Number)
          void navigate({ to: temporalPath({ level: 'day', year: year!, month: month!, day: day! }), search: { ...search, beg: record.ID } })
        }} /> : null}
    </>
  )
}
