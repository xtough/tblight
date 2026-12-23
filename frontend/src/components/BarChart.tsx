import { BarController, BarElement, CategoryScale, Chart, LinearScale, Tooltip, type ChartOptions } from 'chart.js'
import { useEffect, useRef } from 'react'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip)

const TICK_COLOR = '#8a8a9a'
const GRID_COLOR = '#2a2a4a'

function options(horizontal: boolean): ChartOptions<'bar'> {
  const axis = { ticks: { color: TICK_COLOR, font: { size: 11 } }, grid: { color: GRID_COLOR } }
  return {
    locale: 'de-DE',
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

/** Thin imperative wrapper: creates the chart on mount (and when its input changes), destroys it on unmount. */
export function BarChart({ labels, values, color, horizontal = false, label, height = 180 }: BarChartProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    if (!canvasRef.current) return
    const chart = new Chart(canvasRef.current, {
      type: 'bar',
      data: { labels, datasets: [{ data: values, backgroundColor: color }] },
      options: options(horizontal),
    })
    return () => chart.destroy()
  }, [labels, values, color, horizontal])

  return <canvas ref={canvasRef} height={height} aria-label={label} />
}
