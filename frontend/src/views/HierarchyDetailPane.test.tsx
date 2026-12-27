import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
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
  lang: 'de' | 'en' = 'de',
) {
  const client = testQueryClient()
  render(
    <QueryClientProvider client={client}>
      <LocaleProvider initialLang={lang}>
      <HierarchyDetailPane selected={selected} mode="inline" onSelect={onSelect} onClose={onClose} />
      </LocaleProvider>
    </QueryClientProvider>,
  )
  return { onSelect, onClose }
}

describe('HierarchyDetailPane', () => {
  it.each(['de', 'en'] as const)('shows upper hierarchy ratings and flags in %s without translating hints', async (lang) => {
    mockApi({ '/gipfelgruppen/40': { ...fx.gruppeDetail, QGR: 2, KINDFGR: 0, KINDFGR_HINT: 'Kinder möglich', B: 'T' } })
    const { onSelect } = renderPane({ level: 'gruppe', id: 40 }, undefined, undefined, lang)
    const aside = await screen.findByRole('complementary', { name: 'Gruppe am Falkenstein' })
    expect(aside).toHaveTextContent('★★')
    expect(screen.getByTitle('Kinder möglich')).toHaveTextContent('~')
    expect(aside).toHaveTextContent(lang === 'de' ? 'Kinderfreundlichkeit' : 'Child-friendliness')
    expect(aside).toHaveTextContent(lang === 'de' ? 'bedeutend' : 'notable')
    await userEvent.setup().click(await screen.findByText('Falkenstein'))
    expect(onSelect).toHaveBeenCalledWith('gipfel', 89)
  })

  it.each(['de', 'en'] as const)('shows area quality zero and its notable flag in %s', async (lang) => {
    mockApi({ '/gebiete/12': { ...fx.gebietDetail, Q: 0, B: 'T' } })
    renderPane({ level: 'gebiet', id: 12 }, undefined, undefined, lang)
    const aside = await screen.findByRole('complementary', { name: 'Schrammsteine' })
    expect(aside).toHaveTextContent('~')
    expect(aside).toHaveTextContent(lang === 'de' ? 'Qualität' : 'Quality')
    expect(aside).toHaveTextContent(lang === 'de' ? 'bedeutend' : 'notable')
  })

  it.each(['de', 'en'] as const)('shows a notable region in %s', async (lang) => {
    mockApi({ '/regionen/1': { ...fx.regionDetail, B: 'T' } })
    renderPane({ level: 'region', id: 1 }, undefined, undefined, lang)
    const aside = await screen.findByRole('complementary', { name: 'Sächsische Schweiz' })
    expect(aside).toHaveTextContent(lang === 'de' ? 'bedeutend' : 'notable')
  })

  it('hides absent group metadata and inactive flags', async () => {
    mockApi({ '/gipfelgruppen/40': fx.gruppeDetail })
    renderPane({ level: 'gruppe', id: 40 })
    const aside = await screen.findByRole('complementary', { name: 'Gruppe am Falkenstein' })
    expect(aside).not.toHaveTextContent('Kinderfreundlichkeit')
    expect(aside).not.toHaveTextContent('Qualität')
    expect(aside).not.toHaveTextContent('bedeutend')
  })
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

  it('renders Gipfel routes with inline jump and original grades', async () => {
    mockApi({
      '/gipfel/88': {
        ...fx.gipfelDetail,
        wege: [
          { ...fx.gipfelDetail.wege[0]!, GRDSP: 2, GRDSP_TEXT: '2', GRDO: '4-' },
          { ...fx.gipfelDetail.wege[1]!, GRDX: 0, GRAD_TEXT: null, GRDSP: 3, GRDSP_TEXT: '3', GRDO: null },
        ],
      },
    })
    renderPane({ level: 'gipfel', id: 88 })

    const aside = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(aside).toHaveTextContent('2 / IV [4-]')
    expect(aside).toHaveTextContent('3')
  })

  it('renders full TB6 WegDetail metadata and navigates on parent/variant clicks', async () => {
    const user = userEvent.setup()
    mockApi({
      '/wege/7': {
        ...fx.wegDetail,
        NAME2: 'Klassiker am Turm',
        GRDSP: 2,
        GRDSP_TEXT: '2',
        SI: 0,
        SI_AKZ: '±',
        SI_TEXT: 'durchschnittlich gesichert',
        AUSRICHTUNG: 4,
        AUSRICHTUNG_HR: 'SW',
        AUSRICHTUNG_TEXT: 'Südwesten',
        STATUS: 3,
        STATUS_TEXT: 'Sperrung',
        NR: 14,
        EB_TEXT: '1905 O. Schuster',
        B: 'T',
        X: 'T',
        PRIVAT: 'F',
        A_HEINI: 'T',
        W_HEINI: 2,
        W_HEINI_TEXT: '**',
        GRAD_HEINI_TEXT: 'V',
        GRAD_RP_HEINI_TEXT: 'VI',
        A_KKF: 'F',
        W_KKF: 14,
        W_KKF_TEXT: '° *',
        W_KKF_KLASSIKER: true,
        GRAD_KKF_TEXT: 'V',
        NOTIZ: 'Persönliche Routennotiz',
        lage: [{ LAGE: 'sonnig' }],
        eignung: [{ EIGNUNG: 'Kinder' }],
        info: [{ INFO: 'sandig' }],
        parent_weg: { ID: 100, WEG: 'Hauptweg', GRDX: 5, GRAD_TEXT: 'IV', GRDSP: null, GRDSP_TEXT: null, GRDO: null },
        varianten: [
          { ID: 101, WEG: 'Direkte Ausstiegsvariante', GRDX: 9, GRAD_TEXT: 'VIIb', GRDSP: 1, GRDSP_TEXT: '1', GRDO: null },
        ],
      },
    })

    const { onSelect } = renderPane({ level: 'weg', id: 7 })
    const aside = await screen.findByRole('complementary', { name: 'Alter Weg' })
    expect(aside).toHaveTextContent('Klassiker am Turm')
    expect(screen.getByRole('status')).toHaveTextContent('Sperrung')
    expect(aside).toHaveTextContent('bedeutend')
    expect(aside).toHaveTextContent('markiert')
    expect(aside).not.toHaveTextContent('privat')
    expect(aside).toHaveTextContent('Sprung')
    expect(aside).toHaveTextContent('± durchschnittlich gesichert')
    expect(aside).toHaveTextContent('1905 O. Schuster')
    expect(aside).toHaveTextContent('14')
    expect(aside).toHaveTextContent('Kletterführer')
    expect(aside).toHaveTextContent('! · ** · V RP VI')
    expect(aside).toHaveTextContent('° * (Klassiker) · V')
    expect(aside).toHaveTextContent('SW (Südwesten)')
    expect(aside).toHaveTextContent('sonnig')
    expect(aside).toHaveTextContent('Kinder')
    expect(aside).toHaveTextContent('sandig')
    expect(aside).toHaveTextContent('Persönliche Routennotiz')

    await user.click(screen.getByRole('button', { name: /Hauptweg/ }))
    expect(onSelect).toHaveBeenCalledWith('weg', 100)

    await user.click(screen.getByRole('button', { name: /Direkte Ausstiegsvariante/ }))
    expect(onSelect).toHaveBeenCalledWith('weg', 101)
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
