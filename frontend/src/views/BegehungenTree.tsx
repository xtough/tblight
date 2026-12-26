import { useQueries, useQuery, type UseQueryResult } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Button, Tree, TreeItem, TreeItemContent, type Key, type Selection } from 'react-aria-components'
import { queries } from '../api/queries.ts'
import type {
  BegehungenTreeDayItem,
  BegehungenTreeResponse,
  RoleSplitCounts,
  TemporalFilterParams,
} from '../api/types.ts'
import { Empty, QueryView } from '../components/StateViews.tsx'
import { formatCount } from '../domain/format.ts'
import {
  formatDayShort,
  formatMonthName,
  formatRoleBreakdown,
  parseTemporalNodeKey,
  temporalNodeKey,
  type TemporalNodeKey,
  type TemporalSelection,
} from '../domain/temporal.ts'
import { useI18n, type I18n } from '../i18n/LocaleProvider.tsx'
import viewStyles from './BegehungenView.module.css'
import styles from './WegeTree.module.css'

interface ChildQuerySpec {
  level: 'month' | 'day'
  year: number
  month?: number
}

function toChildQuerySpec(key: string): ChildQuerySpec | null {
  const parsed = parseTemporalNodeKey(key)
  if (!parsed) return null
  if (parsed.level === 'year') return { level: 'month', year: parsed.year }
  if (parsed.level === 'month') return { level: 'day', year: parsed.year, month: parsed.month }
  return null
}

type ResultMap = Map<string, UseQueryResult<BegehungenTreeResponse>>

function renderBranchState(
  nodeKey: string,
  result: UseQueryResult<BegehungenTreeResponse> | undefined,
  t: I18n['t'],
): ReactNode | null {
  if (!result || result.isPending) {
    return (
      <TreeItem id={`${nodeKey}:loading`} textValue={t('state.loading')} isDisabled className={styles.item}>
        <TreeItemContent>
          <div className={styles.row}>
            <span className="text-dim">{t('state.loading')}</span>
          </div>
        </TreeItemContent>
      </TreeItem>
    )
  }
  if (result.isError) {
    return (
      <TreeItem
        id={`${nodeKey}:error`}
        textValue={t('state.retry')}
        onAction={() => void result.refetch()}
        className={styles.item}
      >
        <TreeItemContent>
          <div className={`${styles.row} ${styles.errorRow}`}>
            <span>{t('state.loadFailed', { reason: result.error.message })}</span>
            <Button className={styles.retryBtn} onPress={() => void result.refetch()}>
              {t('state.retry')}
            </Button>
          </div>
        </TreeItemContent>
      </TreeItem>
    )
  }
  return null
}

function BucketCount({ counts, days }: { counts: RoleSplitCounts; days?: number }) {
  const { t, locale } = useI18n()
  const fmt = (n: number) => formatCount(n, locale)
  const breakdown = formatRoleBreakdown(
    counts,
    {
      lead: t('begehungen.leadShort'),
      follow: t('begehungen.followShort'),
      attempt: t('begehungen.attemptShort'),
      other: t('begehungen.otherShort'),
    },
    fmt,
  )
  return (
    <span className={styles.count}>
      {fmt(counts.N_TOTAL)}
      {breakdown ? ` (${breakdown})` : ''}
      {days !== undefined ? ` · ${t('begehungen.daysCount', { count: fmt(days) })}` : ''}
    </span>
  )
}

function renderDayItem(day: BegehungenTreeDayItem, i18n: I18n): ReactNode {
  const sel: TemporalSelection = { level: 'day', year: day.YEAR, month: day.MONTH, day: day.DAY }
  const key = temporalNodeKey(sel)
  const label = formatDayShort(day.YEAR, day.MONTH, day.DAY, i18n.locale)
  return (
    <TreeItem key={key} id={key} textValue={`${label} ${day.DATUM}`} className={styles.item}>
      <TreeItemContent>
        <div className={styles.row}>
          <span className={styles.branchName}>{label}</span>
          {day.GEBIETE ? <span className={viewStyles.areasHint}>{day.GEBIETE}</span> : null}
          {day.N_NOTIZEN > 0 ? (
            <span className={viewStyles.noteBadge} title={i18n.t('begehungen.dayNoteBadge')}>
              {i18n.t('begehungen.dayNoteBadge')}
            </span>
          ) : null}
          <BucketCount counts={day} />
        </div>
      </TreeItemContent>
    </TreeItem>
  )
}

export function BegehungenTree({
  filters,
  autoExpandedKeys,
  selectedKey,
  onSelect,
}: {
  filters: TemporalFilterParams
  autoExpandedKeys: TemporalNodeKey[]
  selectedKey: TemporalNodeKey | undefined
  onSelect: (selection: TemporalSelection) => void
}) {
  const i18n = useI18n()
  const [userOverrides, setUserOverrides] = useState<Map<string, boolean>>(() => new Map())

  const expandedKeys = new Set<Key>()
  for (const k of autoExpandedKeys) {
    if (userOverrides.get(k) !== false) expandedKeys.add(k)
  }
  for (const [k, isOpen] of userOverrides) {
    if (isOpen) expandedKeys.add(k)
  }

  const rootQuery = useQuery(queries.begehungenTree({ ...filters, level: 'year' }))

  const expandedSpecs = [...expandedKeys]
    .map((k) => {
      const key = String(k)
      const spec = toChildQuerySpec(key)
      return spec ? { key, spec } : null
    })
    .filter((entry): entry is { key: string; spec: ChildQuerySpec } => entry !== null)

  const childQueries = useQueries({
    queries: expandedSpecs.map(({ spec }) => queries.begehungenTree({ ...filters, ...spec })),
  })

  const results: ResultMap = new Map()
  expandedSpecs.forEach(({ key }, idx) => {
    const res = childQueries[idx]
    if (res) results.set(key, res)
  })

  const handleExpandedChange = (next: Set<Key>) => {
    setUserOverrides((prev) => {
      const updated = new Map(prev)
      for (const k of next) {
        const s = String(k)
        if (!expandedKeys.has(s)) updated.set(s, true)
      }
      for (const k of expandedKeys) {
        const s = String(k)
        if (!next.has(s)) updated.set(s, false)
      }
      return updated
    })
  }

  const toggleKey = (key: string) => {
    const next = new Set(expandedKeys)
    if (next.has(key)) next.delete(key)
    else next.add(key)
    handleExpandedChange(next)
  }

  const handleSelectionChange = (selection: Selection) => {
    if (selection === 'all') return
    const [first] = selection
    if (first === undefined) return
    const parsed = parseTemporalNodeKey(String(first))
    if (parsed) onSelect(parsed)
  }

  return (
    <QueryView query={rootQuery}>
      {(root) => {
        const years = root.level === 'year' ? root.items : []
        if (!years.length) return <Empty>{i18n.t('begehungen.empty')}</Empty>

        return (
          <div className={styles.wrap}>
            <Tree
              aria-label={i18n.t('begehungen.tree')}
              className={styles.tree}
              selectionMode="single"
              selectionBehavior="replace"
              selectedKeys={selectedKey ? [selectedKey] : []}
              onSelectionChange={handleSelectionChange}
              expandedKeys={expandedKeys}
              onExpandedChange={handleExpandedChange}
            >
              {years.map((yr) => {
                const yearKey = temporalNodeKey({ level: 'year', year: yr.YEAR })
                const yearExpanded = expandedKeys.has(yearKey)
                const yearRes = yearExpanded ? results.get(yearKey) : undefined
                const yearState = yearExpanded ? renderBranchState(yearKey, yearRes, i18n.t) : null
                const months = yearRes?.data?.level === 'month' ? yearRes.data.items : []

                return (
                  <TreeItem
                    key={yearKey}
                    id={yearKey}
                    textValue={String(yr.YEAR)}
                    hasChildItems
                    onAction={() => toggleKey(yearKey)}
                    className={styles.item}
                  >
                    <TreeItemContent>
                      <div className={styles.row}>
                        <Button slot="chevron" className={styles.chevron}>
                          ▸
                        </Button>
                        <span className={styles.branchName}>{yr.YEAR}</span>
                        {yr.N_NOTIZEN > 0 ? (
                          <span className={viewStyles.noteBadge} title={i18n.t('begehungen.dayNoteBadge')}>
                            {yr.N_NOTIZEN}
                          </span>
                        ) : null}
                        <BucketCount counts={yr} days={yr.N_TAGE} />
                      </div>
                    </TreeItemContent>
                    {yearState}
                    {yearExpanded && !yearState
                      ? months.map((mo) => {
                          const monthKey = temporalNodeKey({ level: 'month', year: mo.YEAR, month: mo.MONTH })
                          const monthExpanded = expandedKeys.has(monthKey)
                          const monthRes = monthExpanded ? results.get(monthKey) : undefined
                          const monthState = monthExpanded ? renderBranchState(monthKey, monthRes, i18n.t) : null
                          const days = monthRes?.data?.level === 'day' ? monthRes.data.items : []
                          const monthLabel = formatMonthName(mo.MONTH, i18n.locale)

                          return (
                            <TreeItem
                              key={monthKey}
                              id={monthKey}
                              textValue={monthLabel}
                              hasChildItems
                              onAction={() => toggleKey(monthKey)}
                              className={styles.item}
                            >
                              <TreeItemContent>
                                <div className={styles.row}>
                                  <Button slot="chevron" className={styles.chevron}>
                                    ▸
                                  </Button>
                                  <span className={styles.branchName}>{monthLabel}</span>
                                  {mo.N_NOTIZEN > 0 ? (
                                    <span className={viewStyles.noteBadge} title={i18n.t('begehungen.dayNoteBadge')}>
                                      {mo.N_NOTIZEN}
                                    </span>
                                  ) : null}
                                  <BucketCount counts={mo} days={mo.N_TAGE} />
                                </div>
                              </TreeItemContent>
                              {monthState}
                              {monthExpanded && !monthState ? days.map((d) => renderDayItem(d, i18n)) : null}
                            </TreeItem>
                          )
                        })
                      : null}
                  </TreeItem>
                )
              })}
            </Tree>
          </div>
        )
      }}
    </QueryView>
  )
}
