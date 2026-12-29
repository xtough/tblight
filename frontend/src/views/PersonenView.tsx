import { useNavigate, useSearch } from '@tanstack/react-router'
import { useState } from 'react'
import {
  Button,
  Checkbox,
  Label,
  ListBox,
  ListBoxItem,
  Popover,
  Select,
  SelectValue,
} from 'react-aria-components'
import { useOwner, usePersonen } from '../api/queries.ts'
import type { Person, PersonDetail } from '../api/types.ts'
import { Tag } from '../components/Badges.tsx'
import { DataTable } from '../components/DataTable.tsx'
import { FilterBar, PrimaryButton, SearchField } from '../components/FilterBar.tsx'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatCount, orDash } from '../domain/format.ts'
import { filterAndSortPersonen, formatPersonListName, personMatchesQuery } from '../domain/personen.ts'
import type { PersonenSearch, PersonenSort } from '../domain/search.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import { BegehungDetailPanel } from './BegehungDetailPanel.tsx'
import { PersonCreatePanel, PersonDetailPanel } from './PersonDetailPanel.tsx'
import styles from './PersonenView.module.css'

export function PersonenView() {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const search = useSearch({ from: '/personen' })
  const navigate = useNavigate({ from: '/personen' })

  const ownerQuery = useOwner()
  const hasOwner = Boolean(ownerQuery.data?.owner)
  const needsOwnerSetup = ownerQuery.isSuccess && !hasOwner
  const personenQuery = usePersonen()

  const [creating, setCreating] = useState(false)
  const [promoteError, setPromoteError] = useState<string | null>(null)

  const updateSearch = (patch: Partial<PersonenSearch>, replace = true) => {
    void navigate({
      search: (prev) => ({ ...prev, ...patch }),
      replace,
    })
  }

  const sortMode: PersonenSort = search.sort ?? 'name'
  const partnersOnly = hasOwner && search.partners === 1

  const sortItems: { id: PersonenSort; label: string }[] = [
    { id: 'name', label: t('personen.sortName') },
    { id: 'count', label: t('personen.sortCount') },
    { id: 'recent', label: t('personen.sortRecent') },
  ]

  const hasDetailOpen = creating || search.person !== undefined

  const handleCreated = (created: PersonDetail, error?: string) => {
    setCreating(false)
    setPromoteError(error ?? null)
    const keepQuery = search.q && personMatchesQuery(created, search.q) ? search.q : undefined
    updateSearch({ person: created.ID, partners: undefined, q: keepQuery, beg: undefined }, false)
  }

  return (
    <>
      <FilterBar>
        <SearchField
          label={t('filter.search')}
          placeholder={t('personen.searchPlaceholder')}
          value={search.q ?? ''}
          onChange={(val) => updateSearch({ q: val.trim() ? val : undefined })}
        />

        {hasOwner ? (
          <Checkbox
            className={styles.partnersToggle}
            isSelected={partnersOnly}
            onChange={(checked) => updateSearch({ partners: checked ? 1 : undefined })}
          >
            <span className={styles.partnersBox} aria-hidden="true">
              {partnersOnly ? '✓' : ''}
            </span>
            <span>{t('personen.partnersOnly')}</span>
          </Checkbox>
        ) : null}

        <Select
          className={styles.sortField}
          selectedKey={sortMode}
          onSelectionChange={(key) => {
            const next = key === 'count' || key === 'recent' ? key : undefined
            updateSearch({ sort: next })
          }}
        >
          <Label className={styles.sortLabel}>{t('personen.sortLabel')}</Label>
          <Button className={styles.sortSelect}>
            <SelectValue />
            <span aria-hidden="true">▾</span>
          </Button>
          <Popover className={styles.sortPopover}>
            <ListBox className={styles.sortListbox} items={sortItems}>
              {(item) => (
                <ListBoxItem id={item.id} className={styles.sortOption} textValue={item.label}>
                  {item.label}
                </ListBoxItem>
              )}
            </ListBox>
          </Popover>
        </Select>

        <div className={styles.addWrap}>
          <PrimaryButton
            onPress={() => {
              setPromoteError(null)
              setCreating(true)
              if (search.beg !== undefined) updateSearch({ beg: undefined })
            }}
          >
            {t('personen.add')}
          </PrimaryButton>
        </div>
      </FilterBar>

      {needsOwnerSetup ? <output className={styles.ownerNotice}>{t('personen.ownerSetupNotice')}</output> : null}

      <div className={hasDetailOpen ? `${styles.workspace} ${styles.workspaceSplit}` : styles.workspace}>
        <div className={styles.master}>
          <QueryView query={personenQuery}>
            {(allPersonen) => {
              const rows = filterAndSortPersonen(allPersonen, {
                query: search.q,
                partnersOnly,
                sort: sortMode,
                locale,
              })
              if (rows.length === 0) return <Empty>{t('personen.empty')}</Empty>
              return (
                <>
                  <p className={styles.countSummary}>{t('pager.total', { count: fmt(rows.length) })}</p>
                  <DataTable<Person>
                    label={t('personen.tableLabel')}
                    rows={rows}
                    rowKey={(p) => p.ID}
                    rowClassName={(p) => (p.ID === search.person && !creating ? styles.selectedRow : undefined)}
                    onRowClick={(p) => {
                      setPromoteError(null)
                      setCreating(false)
                      updateSearch({ person: p.ID, beg: undefined }, false)
                    }}
                    columns={[
                      {
                        header: t('personen.colName'),
                        cell: (p) => (
                          <div className={styles.nameCell}>
                            <strong>{formatPersonListName(p)}</strong>
                            {p.IS_OWNER ? (
                              <span className={styles.ownerBadge}>{t('personen.badgeOwner')}</span>
                            ) : p.IS_NUTZER ? (
                              <Tag>{t('personen.badgeUser')}</Tag>
                            ) : null}
                          </div>
                        ),
                      },
                      {
                        header: t('personen.colNickname'),
                        cell: (p) => (p.SPITZNAME ? <Tag>{p.SPITZNAME}</Tag> : '–'),
                      },
                      {
                        header: t('personen.colAscents'),
                        cell: (p) => fmt(p.N_BEGEHUNGEN),
                      },
                      {
                        header: t('personen.colLastClimbed'),
                        cell: (p) => orDash(p.LAST_DATUM),
                      },
                    ]}
                  />
                </>
              )
            }}
          </QueryView>
        </div>

        {creating ? (
          <PersonCreatePanel
            canSetOwner={needsOwnerSetup}
            defaultSetOwner={needsOwnerSetup && (personenQuery.data?.length ?? 0) === 0}
            onClose={() => setCreating(false)}
            onCreated={handleCreated}
          />
        ) : search.person !== undefined ? (
          <PersonDetailPanel
            key={search.person}
            id={search.person}
            canPromoteOwner={needsOwnerSetup}
            initialError={promoteError}
            onClose={() => {
              setPromoteError(null)
              updateSearch({ person: undefined, beg: undefined }, false)
            }}
            onOpenBegehung={(begId) => updateSearch({ beg: begId }, false)}
            onDeleted={() => {
              setPromoteError(null)
              updateSearch({ person: undefined, beg: undefined })
            }}
          />
        ) : null}
      </div>

      {search.beg !== undefined ? (
        <BegehungDetailPanel
          id={search.beg}
          onClose={() => updateSearch({ beg: undefined }, false)}
        />
      ) : null}
    </>
  )
}
