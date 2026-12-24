import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip, type ChartOptions } from 'chart.js'
import { useEffect, useRef } from 'react'
import { useI18n } from '../i18n/LocaleProvider.tsx'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip)

const TICK_COLOR = '#8a8a9a'
const GRID_COLOR = '#2a2a4a'

function options(horizontal: boolean, locale: string): ChartOptions<'bar'> {
  const axis = { ticks: { color: TICK_COLOR, font: { size: 11 } }, grid: { color: GRID_COLOR } }
  return {
    locale,
    indexAxis: horizontal ? 'y' : 'x',
    plugins: { legend: { display: false } },
    scales: { x: axis, y: axis },
  }
}

interface BarChartProps {
  labels: string[]
  values: number[]
  color: string
  horizontal?: boolean
  label: string
  height?: number
}

/** Thin imperative wrapper: creates the chart on mount (and when its input or the UI locale changes), destroys it on unmount. */
export function BarChart({ labels, values, color, horizontal = false, label, height = 180 }: BarChartProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const { locale } = useI18n()

  useEffect(() => {
    if (!canvasRef.current) return
    const chart = new Chart(canvasRef.current, {
      type: 'bar',
      data: { labels, datasets: [{ data: values, backgroundColor: color }] },
      options: options(horizontal, locale),
    })
    return () => chart.destroy()
  }, [labels, values, color, horizontal, locale])

  return <canvas ref={canvasRef} height={height} aria-label={label} />
}
