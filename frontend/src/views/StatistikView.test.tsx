import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { mockApi, renderApp } from '../test/render.tsx'

const charts = vi.hoisted(() => ({ live: new Set<object>(), created: 0, configs: [] as unknown[] }))

vi.mock('chart.js', () => {
  class Chart {
    static register() {}
    data: { labels: unknown[]; datasets: { data: unknown[] }[] }
    options: { locale?: string }
    constructor(_canvas: unknown, config: { data: Chart['data']; options: Chart['options'] }) {
      this.data = config.data
      this.options = config.options
      charts.created++
      charts.configs.push(config)
      charts.live.add(this)
    }
    destroy() {
      charts.live.delete(this)
    }
  }
  return { Chart, BarController: {}, BarElement: {}, CategoryScale: {}, LinearScale: {}, Tooltip: {} }
})

afterEach(() => {
  vi.unstubAllGlobals()
  charts.live.clear()
  charts.created = 0
  charts.configs = []
})

describe('Statistik view', () => {
  it('Statistics render from current data', async () => {
    mockApi({ '/stats': fx.stats })
    renderApp('/statistik')
    expect(await screen.findByText('3279')).toBeInTheDocument()
    expect(screen.getByText('verschiedene Wege').previousSibling).toHaveTextContent('2500')
    expect(screen.getByText('Erste Begehung').previousSibling).toHaveTextContent('1882')
    expect(screen.getByText('Letzte Begehung').previousSibling).toHaveTextContent('2026')
    for (const name of ['Begehungen pro Jahr', 'Gradverteilung', 'Top Seilpartner', 'Meistbesuchte Gebiete']) {
      expect(screen.getByLabelText(name).tagName).toBe('CANVAS')
    }
    await waitFor(() => expect(charts.live.size).toBe(4))
    const yearChart = [...charts.live][0] as { data: { labels: unknown[]; datasets: { data: unknown[] }[] } }
    expect(yearChart.data.labels).toEqual(['2024', '2025'])
    expect(yearChart.data.datasets[0]?.data).toEqual([120, 140])
  })

  it('destroys all chart instances when leaving the view', async () => {
    mockApi({ '/stats': fx.stats, '/regionen': fx.regionen, '/gebiete': fx.gebiete })
    const user = userEvent.setup()
    renderApp('/statistik')
    await waitFor(() => expect(charts.live.size).toBe(4))
    await user.click(screen.getByRole('link', { name: 'Gebiete & Gipfel' }))
    await screen.findByText('Schrammsteine')
    expect(charts.live.size).toBe(0)
    expect(charts.created).toBe(4)
  })

  it('recreates the charts with the new locale when the language changes', async () => {
    mockApi({ '/stats': fx.stats })
    const user = userEvent.setup()
    renderApp('/statistik')
    await waitFor(() => expect(charts.live.size).toBe(4))
    const locales = () => [...charts.live].map((c) => (c as { options: { locale?: string } }).options.locale)
    expect(locales()).toEqual(['de-DE', 'de-DE', 'de-DE', 'de-DE'])

    await user.click(screen.getByRole('radio', { name: 'English' }))

    await waitFor(() => expect(locales()).toEqual(['en-US', 'en-US', 'en-US', 'en-US']))
    expect(charts.created).toBe(8)
  })
})
