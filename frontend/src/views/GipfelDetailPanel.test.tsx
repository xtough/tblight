import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { GipfelDetail } from '../api/types.ts'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import * as fx from '../test/fixtures.ts'
import { mockApi, requestUrl, testQueryClient } from '../test/render.tsx'
import { GipfelDetailPanel } from './GipfelDetailPanel.tsx'

afterEach(() => vi.unstubAllGlobals())

function renderSummit(data: GipfelDetail, lang: 'de' | 'en' = 'de', mode: 'inline' | 'responsive' = 'inline') {
  mockApi({ '/gipfel/88': data })
  const onOpenWeg = vi.fn<(id: number) => void>()
  render(
    <QueryClientProvider client={testQueryClient()}>
      <LocaleProvider initialLang={lang}>
        <GipfelDetailPanel id={88} onClose={() => {}} onOpenWeg={onOpenWeg} mode={mode} />
      </LocaleProvider>
    </QueryClientProvider>,
  )
  return onOpenWeg
}

describe('summit metadata', () => {
  it('edits inline and returns to updated read details without losing metadata', async () => {
    let data = { ...fx.gipfelDetail, NAME2: 'Keep alias', GPS_B: 0, SPERRDATAB: 46, SPERRDATBIS: 150 }
    const spy = mockApi({ '/gipfel/88': () => data, '/gebiete': fx.gebiete, '/gipfelgruppen': [], '/gipfeltypen': [], '/q': [], '/status': [] })
    const original = spy.getMockImplementation()!
    spy.mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === 'PUT' && requestUrl(input).pathname === '/api/gipfel/88') {
        const payload = await input.clone().json() as { GIPFEL: string }
        data = { ...data, GIPFEL: payload.GIPFEL }
        return new Response(JSON.stringify(data), { status: 200 })
      }
      return original(input, init)
    })
    render(<QueryClientProvider client={testQueryClient()}><GipfelDetailPanel id={88} mode="inline" onClose={() => {}} onOpenWeg={() => {}} /></QueryClientProvider>)
    const user = userEvent.setup()
    const panel = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    await user.click(within(panel).getByRole('button', { name: 'Bearbeiten' }))
    await user.clear(screen.getByRole('textbox', { name: 'Name' }))
    await user.type(screen.getByRole('textbox', { name: 'Name' }), 'Renamed summit')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    await screen.findByRole('complementary', { name: 'Renamed summit' })
    await waitFor(() => expect(screen.queryByRole('textbox', { name: 'Name' })).not.toBeInTheDocument())
    expect(screen.getByRole('complementary')).toHaveTextContent('Keep alias')
    const write = spy.mock.calls.find(([input]) => input instanceof Request && input.method === 'PUT')![0] as Request
    expect(await write.json()).toEqual({ GIPFEL: 'Renamed summit', GEBIET_ID: 12 })
  })

  it.each(['de', 'en'] as const)('shows full metadata and keeps route navigation in %s', async (lang) => {
    const onOpenWeg = renderSummit({
      ...fx.gipfelDetail, NAME2: 'Wächter', QG: 3, KINDF: 0, KINDF_HINT: 'Kinder möglich',
      GPS_B: 0, GPS_L: 14.25, STATUS: 2, STATUS_TEXT: 'zeitweilig', SPERRDATAB: 46, SPERRDATBIS: 150,
      B: 'T', X: 'T', PRIVAT: 'T', OWNER_GIPFEL_NR: 170, OWNER_N_BEGEHUNGEN: 2,
    }, lang, 'responsive')
    const aside = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(aside).toHaveTextContent('Wächter')
    expect(aside).toHaveTextContent('Gipfel')
    expect(aside).toHaveTextContent('★★★')
    expect(screen.getByTitle('Kinder möglich')).toHaveTextContent('~')
    expect(aside).toHaveTextContent('zeitweilig')
    expect(aside).toHaveTextContent(lang === 'de' ? '15. Februar – 30. Mai' : 'February 15 – May 30')
    expect(screen.getByText(lang === 'de' ? 'Breitengrad' : 'Latitude').nextElementSibling).toHaveTextContent('0')
    expect(aside).toHaveTextContent(lang === 'de' ? '14,25' : '14.25')
    expect(aside).toHaveTextContent(lang === 'de' ? '170. eigener Gipfel' : 'Personal summit no. 170')
    expect(aside).toHaveTextContent(lang === 'de' ? '2 eigene Besteigungen' : '2 personal ascents')
    for (const flag of lang === 'de' ? ['bedeutend', 'markiert', 'privat'] : ['notable', 'marked', 'private']) expect(aside).toHaveTextContent(flag)
    expect(aside).toHaveTextContent('Aussichtsreich')
    await userEvent.setup().click(within(aside).getByText('Alter Weg'))
    expect(onOpenWeg).toHaveBeenCalledWith(7)
  })

  it.each([
    [46, 45, '15. Februar – 14. Februar'],
    [46, 0, 'ab 15. Februar'],
    [366, 150, 'bis 30. Mai'],
    [null, null, null],
  ])('keeps unknown positive status and formats bounds %s/%s', async (start, end, expected) => {
    renderSummit({ ...fx.gipfelDetail, STATUS: 99, STATUS_TEXT: null, SPERRDATAB: start, SPERRDATBIS: end })
    const aside = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(aside).toHaveTextContent('Sperrhinweis')
    expect(aside).toHaveTextContent(expected ?? 'Sperrhinweis')
    expect(within(aside).queryByText('Wiederkehrender Sperrzeitraum') === null).toBe(expected === null)
  })

  it('hides empty fields, zero status and absent owner progress while preserving zero quality', async () => {
    renderSummit({ ...fx.gipfelDetail, QG: 0, GIPFELTYP: null, STATUS: 0, SPERRDATAB: 46, SPERRDATBIS: 150, B: 'F', X: 'F', PRIVAT: 'F' })
    const aside = await screen.findByRole('complementary', { name: 'Schrammtorwächter' })
    expect(aside).toHaveTextContent('~')
    for (const absent of ['Kinderfreundlichkeit', 'Breitengrad', 'Längengrad', 'Sperrhinweis', 'Wiederkehrender Sperrzeitraum', 'eigener Gipfel', 'eigene Besteigung', 'bedeutend', 'markiert', 'privat']) expect(aside).not.toHaveTextContent(absent)
  })
})
