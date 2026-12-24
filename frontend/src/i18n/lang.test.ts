import { describe, expect, it } from 'vitest'
import { interpolate, resolveInitialLang, translate } from './lang.ts'

describe('resolveInitialLang', () => {
  it('uses a remembered choice over browser preferences', () => {
    expect(resolveInitialLang('en', ['de-DE'])).toBe('en')
    expect(resolveInitialLang('de', ['en-US'])).toBe('de')
  })

  it('follows the browser by primary language subtag', () => {
    expect(resolveInitialLang(null, ['en-US', 'de'])).toBe('en')
    expect(resolveInitialLang(null, ['de-AT'])).toBe('de')
    expect(resolveInitialLang(null, ['EN-gb'])).toBe('en')
  })

  it('falls back to German when no preference is supported', () => {
    expect(resolveInitialLang(null, ['fr-FR', 'it'])).toBe('de')
    expect(resolveInitialLang(null, [])).toBe('de')
  })

  it('lets a later supported preference win over the fallback', () => {
    expect(resolveInitialLang(null, ['fr-FR', 'en'])).toBe('en')
  })

  it.each(['fr', '', 'EN', 'de-DE'])('ignores an unsupported stored value %j', (stored) => {
    expect(resolveInitialLang(stored, ['en-US'])).toBe('en')
  })
})

describe('interpolate', () => {
  it('replaces placeholders', () => {
    expect(interpolate('Serverfehler {status}: {detail}', { status: 500, detail: 'boom' })).toBe('Serverfehler 500: boom')
  })

  it('keeps unknown placeholders and templates without vars', () => {
    expect(interpolate('{a} {b}', { a: 1 })).toBe('1 {b}')
    expect(interpolate('{a}')).toBe('{a}')
  })
})

describe('translate', () => {
  it('looks up the message of the given language', () => {
    expect(translate('de', 'state.retry')).toBe('Erneut versuchen')
    expect(translate('en', 'state.serverError', { status: 503 })).toBe('Server error 503')
  })
})
