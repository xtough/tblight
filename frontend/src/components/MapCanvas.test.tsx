import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { DEFAULT_MAP_CONFIG, resolveActiveBasemap } from '../domain/map-config.ts'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import MapCanvas from './MapCanvas.tsx'

describe('MapCanvas', () => {
  it('renders a localized WebGL fallback instead of crashing when WebGL is unavailable', () => {
    render(
      <LocaleProvider initialLang="en">
        <MapCanvas items={[]} basemap={resolveActiveBasemap(DEFAULT_MAP_CONFIG)} />
      </LocaleProvider>,
    )
    expect(screen.getByRole('status')).toHaveTextContent('WebGL is unavailable')
  })
})
