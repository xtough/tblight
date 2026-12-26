import type { ReactNode } from 'react'
import { useStats } from '../api/queries.ts'
import type { Stats } from '../api/types.ts'
import { BarChart } from '../components/BarChart.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { DASH, formatCount } from '../domain/format.ts'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './StatistikView.module.css'

const COLORS = {
  yearsLead: '#e94560',
  yearsFollow: '#4ea8de',
  gradesLead: '#f5a623',
  gradesFollow: '#4ea8de',
  partners: '#4caf50',
  areas: '#0f3460',
}

function SummaryCard({ value, label, small = false }: { value: string | number; label: string; small?: boolean }) {
  return (
    <div className={styles.card}>
      <div className={small ? `${styles.val} ${styles.small}` : styles.val}>{value}</div>
      <div className={styles.lbl}>{label}</div>
    </div>
  )
}

function ChartCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className={styles.chartCard}>
      <h3>{title}</h3>
      {children}
    </div>
  )
}

function StatistikContent({ stats }: { stats: Stats }) {
  const { t, locale } = useI18n()
  const s = stats.summary
  const count = (n: number | null | undefined) => formatCount(n || 0, locale)
  const hasYearSplit = stats.per_year.some((r) => r.N_LEAD > 0 || r.N_FOLLOW > 0)
  const hasGradeSplit = stats.grade_dist.some((r) => r.N_LEAD > 0 || r.N_FOLLOW > 0)

  return (
    <>
      <div className={styles.grid}>
        <SummaryCard value={count(s.N_BEGEHUNGEN)} label={t('stats.ascents')} />
        <SummaryCard value={count(s.N_LEAD)} label={t('stats.lead')} />
        <SummaryCard value={count(s.N_FOLLOW)} label={t('stats.follow')} />
        <SummaryCard value={count(s.N_ATTEMPTS)} label={t('stats.attempts')} />
        <SummaryCard value={count(s.N_WEGE)} label={t('stats.routes')} />
        <SummaryCard value={count(s.N_GIPFEL)} label={t('stats.summits')} />
        <SummaryCard value={count(s.N_GEBIETE)} label={t('stats.areas')} />
        <SummaryCard value={(s.ERSTE || DASH).slice(0, 4)} label={t('stats.earliest')} small />
        <SummaryCard value={(s.LETZTE || DASH).slice(0, 4)} label={t('stats.latest')} small />
      </div>

      <div className={styles.charts}>
        <ChartCard title={t('stats.perYear')}>
          {hasYearSplit ? (
            <BarChart
              label={t('stats.perYear')}
              labels={stats.per_year.map((r) => r.JAHR)}
              stacked
              datasets={[
                { label: t('stats.lead'), values: stats.per_year.map((r) => r.N_LEAD), color: COLORS.yearsLead },
                { label: t('stats.follow'), values: stats.per_year.map((r) => r.N_FOLLOW), color: COLORS.yearsFollow },
              ]}
            />
          ) : (
            <BarChart
              label={t('stats.perYear')}
              labels={stats.per_year.map((r) => r.JAHR)}
              values={stats.per_year.map((r) => r.N)}
              color={COLORS.yearsLead}
            />
          )}
        </ChartCard>
        <ChartCard title={t('stats.grades')}>
          {hasGradeSplit ? (
            <BarChart
              label={t('stats.grades')}
              labels={stats.grade_dist.map((r) => r.GRAD)}
              stacked
              datasets={[
                { label: t('stats.lead'), values: stats.grade_dist.map((r) => r.N_LEAD), color: COLORS.gradesLead },
                { label: t('stats.follow'), values: stats.grade_dist.map((r) => r.N_FOLLOW), color: COLORS.gradesFollow },
              ]}
            />
          ) : (
            <BarChart
              label={t('stats.grades')}
              labels={stats.grade_dist.map((r) => r.GRAD)}
              values={stats.grade_dist.map((r) => r.N)}
              color={COLORS.gradesLead}
            />
          )}
        </ChartCard>
        <ChartCard title={t('stats.partners')}>
          <BarChart
            label={t('stats.partners')}
            labels={stats.top_partners.map((r) => r.NAME)}
            values={stats.top_partners.map((r) => r.N)}
            color={COLORS.partners}
            horizontal
          />
        </ChartCard>
        <ChartCard title={t('stats.areasVisited')}>
          <BarChart
            label={t('stats.areasVisited')}
            labels={stats.areas_visited.map((r) => r.GEBIET)}
            values={stats.areas_visited.map((r) => r.N_BEGEHUNGEN)}
            color={COLORS.areas}
            horizontal
          />
        </ChartCard>
      </div>
    </>
  )
}

export function StatistikView() {
  const stats = useStats()
  return <QueryView query={stats}>{(data) => <StatistikContent stats={data} />}</QueryView>
}
