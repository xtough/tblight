import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SummitMapResponse } from '../api/types.ts'
import type { MapCanvasProps } from '../components/MapCanvas.tsx'
import { MAP_CONFIG_STORAGE_KEY } from '../domain/map-config.ts'
import { LocaleProvider, useI18n } from '../i18n/LocaleProvider.tsx'
import SummitMapView from './SummitMapView.tsx'

const lastCanvasProps: { current: MapCanvasProps | null } = { current: null }

vi.mock('../components/MapCanvas.tsx', () => ({
  default: (props: MapCanvasProps) => {
    lastCanvasProps.current = props
    return (
      <div
        data-testid="mock-map-canvas"
        data-preset={props.basemap.preset}
        data-reload={props.reloadToken ?? 0}
        data-attribution={props.basemap.attribution}
      >
        {props.items.map((item) => (
          <button
            key={item.ID}
            type="button"
            onClick={() => props.onSelectSummit?.(item.ID)}
          >
            marker:{item.GIPFEL}:{item.STATUS}
          </button>
        ))}
        <button type="button" onClick={() => props.onTileError?.()}>
          trigger-tile-error
        </button>
      </div>
    )
  },
}))

const SAMPLE_MAP: SummitMapResponse = {
  total: 3,
  positioned: 2,
  unpositioned: 1,
  items: [
    {
      ID: 88,
      GIPFEL: 'Schrammtorwächter',
      NAME2: null,
      GPS_B: 50.91639,
      GPS_L: 14.22167,
      H: 340,
      GIPFELTYP: 'Gipfel',
      GRUPPE_ID: 40,
      GRUPPE: 'Schrammsteine',
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      REGION_ID: 1,
      REGION: 'Sächsische Schweiz',
      LAND_ID: 34,
      LAND: 'Deutschland',
      N_WEGE: 10,
      N_BEGEHUNGEN: 3,
      STATUS: 'led',
    },
    {
      ID: 89,
      GIPFEL: 'Mönch',
      NAME2: null,
      GPS_B: 50.91,
      GPS_L: 14.21,
      H: 310,
      GIPFELTYP: 'Gipfel',
      GRUPPE_ID: 40,
      GRUPPE: 'Schrammsteine',
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      REGION_ID: 1,
      REGION: 'Sächsische Schweiz',
      LAND_ID: 34,
      LAND: 'Deutschland',
      N_WEGE: 5,
      N_BEGEHUNGEN: 0,
      STATUS: 'attempt',
    },
  ],
  unpositioned_items: [
    {
      ID: 90,
      GIPFEL: 'Nebelturm',
      NAME2: null,
      GEBIET_ID: 12,
      GEBIET: 'Schrammsteine',
      STATUS: 'unclimbed',
    },
  ],
}

function LanguageSwitchButton() {
  const { lang, setLang } = useI18n()
  return (
    <button type="button" onClick={() => setLang(lang === 'de' ? 'en' : 'de')}>
      switch-lang
    </button>
  )
}

function setup(options: { hasOwner?: boolean; lang?: 'de' | 'en'; data?: SummitMapResponse } = {}) {
  const { hasOwner = true, lang = 'de', data = SAMPLE_MAP } = options
  const fetchSpy = vi.fn<typeof fetch>(async () => new Response(JSON.stringify(data), { status: 200 }))
  vi.stubGlobal('fetch', fetchSpy)
  const onSelectSummit = vi.fn<(id: number) => void>()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <LocaleProvider initialLang={lang}>
      <QueryClientProvider client={client}>
        <LanguageSwitchButton />
        <SummitMapView
          filters={{ gebiet_id: 12 }}
          hasOwner={hasOwner}
          onSelectSummit={onSelectSummit}
        />
      </QueryClientProvider>
    </LocaleProvider>,
  )
  return { fetchSpy, onSelectSummit }
}

beforeEach(() => {
  localStorage.clear()
  lastCanvasProps.current = null
})

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('SummitMapView', () => {
  it('renders coverage, 4-state legend, switches basemaps, and selects unpositioned summits', async () => {
    const user = userEvent.setup()
    const { onSelectSummit } = setup({ hasOwner: true, lang: 'en' })

    const canvas = await screen.findByTestId('mock-map-canvas')
    expect(canvas).toHaveAttribute('data-preset', 'openfreemap')
    expect(screen.getByText('2 / 3 summits positioned')).toBeInTheDocument()

    // 4-state legend
    const legend = screen.getByLabelText('Legend')
    expect(within(legend).getByText('Led')).toBeInTheDocument()
    expect(within(legend).getByText('Follow only')).toBeInTheDocument()
    expect(within(legend).getByText('Attempt only')).toBeInTheDocument()
    expect(within(legend).getByText('Unclimbed')).toBeInTheDocument()

    // Switch basemap to BKG TopPlusOpen
    await user.selectOptions(screen.getByRole('combobox', { name: 'Basemap' }), 'topplusopen')
    expect(screen.getByTestId('mock-map-canvas')).toHaveAttribute('data-preset', 'topplusopen')
    expect(screen.getByTestId('mock-map-canvas').getAttribute('data-attribution')).toContain(
      'Bundesamt für Kartographie und Geodäsie',
    )
    expect(JSON.parse(localStorage.getItem(MAP_CONFIG_STORAGE_KEY) ?? '{}').preset).toBe('topplusopen')

    // Open unpositioned summits popover and select Nebelturm
    await user.click(screen.getByRole('button', { name: 'Unpositioned (1)' }))
    await user.click(screen.getByRole('button', { name: /Nebelturm/ }))
    expect(onSelectSummit).toHaveBeenCalledWith(90)
  })

  it('uses ownerless climbed/unclimbed legend when no owner exists', async () => {
    setup({ hasOwner: false, lang: 'en' })
    await screen.findByTestId('mock-map-canvas')
    const legend = screen.getByLabelText('Legend')
    expect(within(legend).getByText('Climbed')).toBeInTheDocument()
    expect(within(legend).getByText('Unclimbed')).toBeInTheDocument()
    expect(within(legend).queryByText('Led')).not.toBeInTheDocument()
  })

  it('persists masked Mapy.com API key in localStorage without backend writes and validates custom XYZ URLs', async () => {
    const user = userEvent.setup()
    const { fetchSpy } = setup({ lang: 'en' })
    await screen.findByTestId('mock-map-canvas')

    await user.click(screen.getByRole('button', { name: 'Map settings' }))
    const dialog = await screen.findByRole('dialog', { name: 'Map settings' })

    // Invalid custom XYZ URL rejected with localized error
    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Basemap' }), 'custom-xyz')
    const urlInput = within(dialog).getByRole('textbox', { name: 'Custom XYZ tile URL' })
    await user.type(urlInput, 'javascript:alert(1)/{z}/{x}/{y}')
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Only https://')

    // Missing placeholders rejected
    await user.clear(urlInput)
    await user.type(urlInput, 'https://tiles.example.org/{z}/{x}.png')
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))
    expect(within(dialog).getByRole('alert')).toHaveTextContent('{z}, {x}, and {y}')
    await user.clear(urlInput)

    // Switch to Mapy.com Outdoor, verify masked password input and show/hide toggle
    await user.selectOptions(within(dialog).getByRole('combobox', { name: 'Basemap' }), 'mapy-outdoor')
    const keyInput = within(dialog).getByLabelText('Mapy.com API key (optional)')
    expect(keyInput).toHaveAttribute('type', 'password')
    await user.type(keyInput, 'my-mapy-key')
    await user.click(within(dialog).getByRole('button', { name: 'Show' }))
    expect(keyInput).toHaveAttribute('type', 'text')
    await user.click(within(dialog).getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByTestId('mock-map-canvas')).toHaveAttribute('data-preset', 'mapy-outdoor')
    const stored = JSON.parse(localStorage.getItem(MAP_CONFIG_STORAGE_KEY) ?? '{}')
    expect(stored.mapyApiKey).toBe('my-mapy-key')
    expect(stored.preset).toBe('mapy-outdoor')
    // Zero backend writes!
    expect(fetchSpy.mock.calls.filter(([input]) => input instanceof Request && input.method !== 'GET')).toHaveLength(0)
  })

  it('degrades cleanly on tile errors with Retry and updates labels immediately on DE/EN switch', async () => {
    const user = userEvent.setup()
    const { onSelectSummit } = setup({ lang: 'de' })
    await screen.findByTestId('mock-map-canvas')

    expect(screen.getByText('2 / 3 Gipfel positioniert')).toBeInTheDocument()

    // Trigger offline tile error
    await user.click(screen.getByRole('button', { name: 'trigger-tile-error' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Kartenkacheln konnten nicht geladen werden')

    // Summit selection still works while offline notice is displayed
    await user.click(screen.getByRole('button', { name: 'marker:Schrammtorwächter:led' }))
    expect(onSelectSummit).toHaveBeenCalledWith(88)

    // Switch language to English -> labels & alert update immediately
    await user.click(screen.getByRole('button', { name: 'switch-lang' }))
    expect(screen.getByText('2 / 3 summits positioned')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Map tiles could not be loaded')

    // Retry clears error and bumps reloadToken
    await user.click(screen.getByRole('button', { name: 'Retry' }))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.getByTestId('mock-map-canvas')).toHaveAttribute('data-reload', '1')
  })
})
