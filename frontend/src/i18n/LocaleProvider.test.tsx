import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { STORAGE_KEY } from './lang.ts'
import { LocaleProvider, useI18n } from './LocaleProvider.tsx'

function Probe() {
  const { lang, locale, setLang, t } = useI18n()
  return (
    <>
      <p>{t('state.retry')}</p>
      <p>{`${lang} ${locale}`}</p>
      <button type="button" onClick={() => setLang('en')}>
        en
      </button>
    </>
  )
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('LocaleProvider', () => {
  it('detects the language from the browser when nothing is stored', () => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['en-US', 'de'])
    render(<LocaleProvider><Probe /></LocaleProvider>)
    expect(screen.getByText('Try again')).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
  })

  it('prefers the stored choice', () => {
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['en-US'])
    localStorage.setItem(STORAGE_KEY, 'de')
    render(<LocaleProvider><Probe /></LocaleProvider>)
    expect(screen.getByText('Erneut versuchen')).toBeInTheDocument()
  })

  it('switches at runtime, updates <html lang> and remembers the choice', () => {
    render(<LocaleProvider initialLang="de"><Probe /></LocaleProvider>)
    expect(document.documentElement.lang).toBe('de')
    expect(screen.getByText('de de-DE')).toBeInTheDocument()

    act(() => screen.getByRole('button', { name: 'en' }).click())

    expect(screen.getByText('Try again')).toBeInTheDocument()
    expect(screen.getByText('en en-US')).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
    expect(localStorage.getItem(STORAGE_KEY)).toBe('en')
  })

  it('keeps working when storage is unavailable', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('denied')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('denied')
    })
    vi.spyOn(navigator, 'languages', 'get').mockReturnValue(['fr-FR'])
    render(<LocaleProvider><Probe /></LocaleProvider>)
    expect(screen.getByText('Erneut versuchen')).toBeInTheDocument()
    act(() => screen.getByRole('button', { name: 'en' }).click())
    expect(screen.getByText('Try again')).toBeInTheDocument()
  })

  it('defaults to German without a provider', () => {
    render(<Probe />)
    expect(screen.getByText('Erneut versuchen')).toBeInTheDocument()
  })
})
