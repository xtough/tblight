import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { mockApi, renderApp } from '../test/render.tsx'

interface MockChartConfig {
  data: { labels: unknown[]; datasets: { label?: string; data: unknown[] }[] }
  options: {
    locale?: string
    plugins?: { legend?: { display?: boolean } }
    scales?: { x?: { stacked?: boolean }; y?: { stacked?: boolean } }
  }
}

const charts = vi.hoisted(() => ({ live: new Set<MockChartConfig>(), created: 0, configs: [] as MockChartConfig[] }))

vi.mock('chart.js', () => {
  class Chart {
    static register() {}
    data: MockChartConfig['data']
    options: MockChartConfig['options']
    constructor(_canvas: unknown, config: MockChartConfig) {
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
  return { Chart, BarController: {}, BarElement: {}, CategoryScale: {}, Legend: {}, LinearScale: {}, Tooltip: {} }
})

afterEach(() => {
  vi.unstubAllGlobals()
  charts.live.clear()
  charts.created = 0
  charts.configs = []
})

describe('Statistik view', () => {
  it('Statistics render from current data with lead/follow/attempt summary and stacked charts', async () => {
    mockApi({ '/stats': fx.stats })
    renderApp('/statistik')
    expect(await screen.findByText('3.279')).toBeInTheDocument()
    const main = within(screen.getByRole('main'))
    expect(main.getByText('Vorstieg').previousSibling).toHaveTextContent('2.279')
    expect(main.getByText('Nachstieg').previousSibling).toHaveTextContent('1.000')
    expect(main.getByText('Versuche').previousSibling).toHaveTextContent('218')
    expect(main.getByText('verschiedene Wege').previousSibling).toHaveTextContent('2.500')
    expect(main.getByText('Erste Begehung').previousSibling).toHaveTextContent('1882')
    expect(main.getByText('Letzte Begehung').previousSibling).toHaveTextContent('2026')
    for (const name of ['Begehungen pro Jahr', 'Gradverteilung', 'Top Seilpartner', 'Meistbesuchte Gebiete']) {
      expect(screen.getByLabelText(name).tagName).toBe('CANVAS')
    }
    await waitFor(() => expect(charts.live.size).toBe(4))
    const [yearChart, gradeChart, partnerChart] = [...charts.live]
    expect(yearChart?.data.labels).toEqual(['2024', '2025'])
    expect(yearChart?.data.datasets.map((d) => [d.label, d.data])).toEqual([
      ['Vorstieg', [80, 100]],
      ['Nachstieg', [40, 40]],
    ])
    expect(yearChart?.options.plugins?.legend?.display).toBe(true)
    expect(yearChart?.options.scales?.x?.stacked).toBe(true)
    expect(yearChart?.options.scales?.y?.stacked).toBe(true)

    expect(gradeChart?.data.datasets.map((d) => [d.label, d.data])).toEqual([
      ['Vorstieg', [210, 90]],
      ['Nachstieg', [90, 30]],
    ])
    expect(gradeChart?.options.plugins?.legend?.display).toBe(true)
    expect(partnerChart?.options.plugins?.legend?.display).toBe(false)
  })

  it('destroys all chart instances when leaving the view', async () => {
    mockApi({
      '/stats': fx.stats,
      '/owner': fx.owner,
      '/laender': fx.laender,
      '/regionen': fx.regionen,
      '/gebiete': fx.gebiete,
      '/grade_lookup': fx.grades,
      '/wege/tree': fx.wegTree,
    })
    const user = userEvent.setup()
    renderApp('/statistik')
    await waitFor(() => expect(charts.live.size).toBe(4))
    await user.click(screen.getByRole('link', { name: 'Gebiete & Wege' }))
    await screen.findByRole('treegrid', { name: 'Wege nach Hierarchie' })
    expect(charts.live.size).toBe(0)
    expect(charts.created).toBe(4)
  })

  it('recreates the charts with the new locale when the language changes', async () => {
    mockApi({ '/stats': fx.stats })
    const user = userEvent.setup()
    renderApp('/statistik')
    await waitFor(() => expect(charts.live.size).toBe(4))
    const locales = () => [...charts.live].map((c) => c.options.locale)
    expect(locales()).toEqual(['de-DE', 'de-DE', 'de-DE', 'de-DE'])

    await user.click(screen.getByRole('radio', { name: 'English' }))

    await waitFor(() => expect(locales()).toEqual(['en-US', 'en-US', 'en-US', 'en-US']))
    expect(charts.created).toBe(8)
  })

  it('shows summary labels, localized counts and stacked chart legend labels in English', async () => {
    mockApi({ '/stats': fx.stats })
    renderApp('/statistik', { lang: 'en' })
    expect(await screen.findByText('3,279')).toBeInTheDocument()
    const main = within(screen.getByRole('main'))
    expect(main.getByText('Ascents').previousSibling).toHaveTextContent('3,279')
    expect(main.getByText('Lead').previousSibling).toHaveTextContent('2,279')
    expect(main.getByText('Follow').previousSibling).toHaveTextContent('1,000')
    expect(main.getByText('Attempts').previousSibling).toHaveTextContent('218')
    expect(main.getByText('distinct routes').previousSibling).toHaveTextContent('2,500')
    expect(main.getByText('Summits').previousSibling).toHaveTextContent('1,044')
    expect(main.getByText('Areas').previousSibling).toHaveTextContent('120')
    expect(main.getByText('Earliest ascent').previousSibling).toHaveTextContent('1882')
    expect(main.getByText('Latest ascent').previousSibling).toHaveTextContent('2026')
    for (const name of ['Ascents per year', 'Grade distribution', 'Top rope partners', 'Most visited areas']) {
      expect(screen.getByLabelText(name).tagName).toBe('CANVAS')
      expect(screen.getByRole('heading', { name })).toBeInTheDocument()
    }
    await waitFor(() => expect(charts.live.size).toBe(4))
    const yearChart = [...charts.live][0]
    expect(yearChart?.data.datasets.map((d) => d.label)).toEqual(['Lead', 'Follow'])
  })
})
