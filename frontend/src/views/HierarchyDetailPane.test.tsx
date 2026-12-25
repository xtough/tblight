import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { HierarchyBreadcrumb } from '../components/HierarchyBreadcrumb.tsx'
import { buildBreadcrumbSegments, type BreadcrumbSegment } from '../domain/hierarchy.ts'
import type { HierarchyLevel, ParsedNodeKey } from '../domain/search.ts'
import * as fx from '../test/fixtures.ts'
import { mockApi, testQueryClient } from '../test/render.tsx'
import { HierarchyDetailPane } from './HierarchyDetailPane.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderPane(
  selected: ParsedNodeKey,
  onSelect = vi.fn<(level: HierarchyLevel, id: number) => void>(),
  onClose = vi.fn<() => void>(),
) {
  const client = testQueryClient()
  render(
    <QueryClientProvider client={client}>
      <HierarchyDetailPane selected={selected} mode="inline" onSelect={onSelect} onClose={onClose} />
    </QueryClientProvider>,
  )
  return { onSelect, onClose }
}

describe('HierarchyDetailPane', () => {
  it('renders Land detail and navigates to clicked child Region', async () => {
    const user = userEvent.setup()
    mockApi({ '/laender/34': fx.landDetail })
    const { onSelect } = renderPane({ level: 'land', id: 34 })

    const aside = await screen.findByRole('complementary', { name: 'Deutschland' })
    expect(aside).toHaveTextContent('4.400')
    await user.click(await screen.findByText('Sächsische Schweiz'))
    expect(onSelect).toHaveBeenCalledWith('region', 1)
  })

  it('renders Region detail with note and navigates to clicked child Gebiet', async () => {
    const user = userEvent.setup()
    mockApi({ '/regionen/1': fx.regionDetail })
    const { onSelect } = renderPane({ level: 'region', id: 1 })

    const aside = await screen.findByRole('complementary', { name: 'Sächsische Schweiz' })
    expect(aside).toHaveTextContent('Sandsteinklettern')
    await user.click(await screen.findByText('Schrammsteine'))
    expect(onSelect).toHaveBeenCalledWith('gebiet', 12)
  })

  it('renders Gebiet detail with rock type, scale, groups and ungrouped summits', async () => {
    const user = userEvent.setup()
    mockApi({ '/gebiete/12': fx.gebietDetail })
    const { onSelect } = renderPane({ level: 'gebiet', id: 12 })

    const aside = await screen.findByRole('complementary', { name: 'Schrammsteine' })
    expect(aside).toHaveTextContent('Sandstein')
    expect(aside).toHaveTextContent('sächsisch')
    await user.click(await screen.findByText('Gruppe am Falkenstein'))
    expect(onSelect).toHaveBeenCalledWith('gruppe', 40)
    await user.click(await screen.findByText('Schrammtorwächter'))
    expect(onSelect).toHaveBeenCalledWith('gipfel', 88)
  })

  it('renders Gipfelgruppe detail and navigates to grouped summit', async () => {
    const user = userEvent.setup()
    mockApi({ '/gipfelgruppen/40': fx.gruppeDetail })
    const { onSelect } = renderPane({ level: 'gruppe', id: 40 })

    const aside = await screen.findByRole('complementary', { name: 'Gruppe am Falkenstein' })
    expect(aside).toHaveTextContent('Markante Gruppe')
    await user.click(await screen.findByText('Falkenstein'))
    expect(onSelect).toHaveBeenCalledWith('gipfel', 89)
  })

  it('renders Gipfel detail inline with route quality and navigates to clicked Weg', async () => {
    const user = userEvent.setup()
    mockApi({ '/gipfel/88': fx.gipfelDetail })
    const { onSelect } = renderPane({ level: 'gipfel', id: 88 })

    const aside = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(aside).toHaveTextContent('410 m Höhe')
    expect(aside).toHaveTextContent('★★')
    await user.click(await screen.findByText('Alter Weg'))
    expect(onSelect).toHaveBeenCalledWith('weg', 7)
  })
})

describe('HierarchyBreadcrumb', () => {
  it('renders clickable ancestor buttons and marks the last segment active', async () => {
    const user = userEvent.setup()
    const onSelect = vi.fn<(segment: BreadcrumbSegment) => void>()
    const segments = buildBreadcrumbSegments('Alle', {
      landId: 34,
      landName: 'Deutschland',
      regionId: 1,
      regionName: 'Sächsische Schweiz',
      gebietId: 12,
      gebietName: 'Schrammsteine',
    })
    render(<HierarchyBreadcrumb segments={segments} onSelect={onSelect} />)

    const nav = screen.getByRole('navigation', { name: 'Hierarchiepfad' })
    expect(nav).toHaveTextContent('Alle›Deutschland›Sächsische Schweiz›Schrammsteine')
    expect(screen.getByText('Schrammsteine')).toHaveAttribute('aria-current', 'page')

    await user.click(screen.getByRole('button', { name: 'Deutschland' }))
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ level: 'land', id: 34 }))

    await user.click(screen.getByRole('button', { name: 'Alle' }))
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ level: 'root' }))
  })
})
