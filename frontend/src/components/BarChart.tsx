import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  Legend,
  LinearScale,
  Tooltip,
  type ChartOptions,
} from 'chart.js'
import { useEffect, useRef } from 'react'
import { useI18n } from '../i18n/LocaleProvider.tsx'

Chart.register(BarController, BarElement, CategoryScale, Legend, LinearScale, Tooltip)

const TICK_COLOR = '#8a8a9a'
const GRID_COLOR = '#2a2a4a'
const LEGEND_COLOR = '#eaeaea'

export interface BarDataset {
  label: string
  values: number[]
  color: string
}

function options(horizontal: boolean, stacked: boolean, showLegend: boolean, locale: string): ChartOptions<'bar'> {
  const axis = {
    stacked,
    ticks: { color: TICK_COLOR, font: { size: 11 } },
    grid: { color: GRID_COLOR },
  }
  return {
    locale,
    indexAxis: horizontal ? 'y' : 'x',
    plugins: {
      legend: showLegend
        ? { display: true, labels: { color: LEGEND_COLOR, boxWidth: 12, font: { size: 11 } } }
        : { display: false },
    },
    scales: { x: axis, y: axis },
  }
}

interface CommonProps {
  labels: string[]
  horizontal?: boolean
  label: string
  height?: number
}

interface SingleSeriesProps extends CommonProps {
  values: number[]
  color: string
  datasets?: undefined
  stacked?: undefined
}

interface MultiSeriesProps extends CommonProps {
  datasets: BarDataset[]
  stacked?: boolean
  values?: undefined
  color?: undefined
}

type BarChartProps = SingleSeriesProps | MultiSeriesProps

/** Thin imperative wrapper: creates the chart on mount (and when its input or the UI locale changes), destroys it on unmount. */
export function BarChart(props: BarChartProps) {
  const { labels, horizontal = false, label, height = 180, datasets, stacked = false, values, color } = props
  const { locale } = useI18n()
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    if (!canvasRef.current) return
    const chartDatasets = datasets
      ? datasets.map((d) => ({ label: d.label, data: d.values, backgroundColor: d.color }))
      : [{ data: values, backgroundColor: color }]
    const isStacked = Boolean(datasets && stacked)
    const showLegend = chartDatasets.length > 1
    const chart = new Chart(canvasRef.current, {
      type: 'bar',
      data: { labels, datasets: chartDatasets },
      options: options(horizontal, isStacked, showLegend, locale),
    })
    return () => chart.destroy()
  }, [labels, datasets, values, color, horizontal, stacked, locale])

  return <canvas ref={canvasRef} height={height} aria-label={label} />
}
