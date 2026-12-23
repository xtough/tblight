import type { ReactNode } from 'react'
import { useStats } from '../api/queries.ts'
import type { Stats } from '../api/types.ts'
import { BarChart } from '../components/BarChart.tsx'
import { QueryView } from '../components/StateViews.tsx'
import { DASH } from '../domain/format.ts'
import styles from './StatistikView.module.css'

const COLORS = { years: '#e94560', grades: '#f5a623', partners: '#4caf50', areas: '#0f3460' }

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
  const s = stats.summary
  return (
    <>
      <div className={styles.grid}>
        <SummaryCard value={s.N_BEGEHUNGEN || 0} label="Begehungen" />
        <SummaryCard value={s.N_WEGE || 0} label="verschiedene Wege" />
        <SummaryCard value={s.N_GIPFEL || 0} label="Gipfel" />
        <SummaryCard value={s.N_GEBIETE || 0} label="Gebiete" />
        <SummaryCard value={(s.ERSTE || DASH).slice(0, 4)} label="Erste Begehung" small />
        <SummaryCard value={(s.LETZTE || DASH).slice(0, 4)} label="Letzte Begehung" small />
      </div>

      <div className={styles.charts}>
        <ChartCard title="Begehungen pro Jahr">
          <BarChart
            label="Begehungen pro Jahr"
            labels={stats.per_year.map((r) => r.JAHR)}
            values={stats.per_year.map((r) => r.N)}
            color={COLORS.years}
          />
        </ChartCard>
        <ChartCard title="Gradverteilung">
          <BarChart
            label="Gradverteilung"
            labels={stats.grade_dist.map((r) => r.GRAD)}
            values={stats.grade_dist.map((r) => r.N)}
            color={COLORS.grades}
          />
        </ChartCard>
        <ChartCard title="Top Seilpartner">
          <BarChart
            label="Top Seilpartner"
            labels={stats.top_partners.map((r) => r.NAME)}
            values={stats.top_partners.map((r) => r.N)}
            color={COLORS.partners}
            horizontal
          />
        </ChartCard>
        <ChartCard title="Meistbesuchte Gebiete">
          <BarChart
            label="Meistbesuchte Gebiete"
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
