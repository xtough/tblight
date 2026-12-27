import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BegehungDetail } from '../api/types.ts'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import * as fx from '../test/fixtures.ts'
import { currentUrl, mockApi, renderApp, testQueryClient } from '../test/render.tsx'
import { BegehungDetailPanel } from './BegehungDetailPanel.tsx'

afterEach(() => vi.unstubAllGlobals())

const populated: BegehungDetail = {
  ...fx.begehungDetail, GEZ: 17, DU: 'T', DU_TEXT: 'Sommer 1917', OWNER_BEG_NR: 1, OWNER_VORSTIEG_NR: 0,
  seilschaft: fx.begehungDetail.seilschaft.map((s, i) => ({ ...s, NOTIZ: i === 1 ? 'Am Ausstieg geholfen' : null })),
}

function renderAscent(data: BegehungDetail, lang: 'de' | 'en' = 'de') {
  mockApi({ '/begehungen/501': data })
  render(
    <QueryClientProvider client={testQueryClient()}>
      <LocaleProvider initialLang={lang}><BegehungDetailPanel id={501} onClose={() => {}} /></LocaleProvider>
    </QueryClientProvider>,
  )
}

describe('ascent metadata', () => {
  it.each(['de', 'en'] as const)('shows numbering, zero cumulative leads and member notes in %s', async (lang) => {
    renderAscent(populated, lang)
    const dialog = await screen.findByRole('dialog', { name: 'Sommer 1917' })
    const routeLabel = screen.getByText(lang === 'de' ? 'Historische Wegbegehung Nr.' : 'Historical route ascent no.')
    expect(routeLabel.nextElementSibling).toHaveTextContent('17')
    const leadsLabel = screen.getByText(lang === 'de' ? 'Eigene Vorstiege bis hier' : 'Personal leads through this ascent')
    expect(leadsLabel.nextElementSibling).toHaveTextContent('0')
    expect(dialog).toHaveTextContent(lang === 'de' ? 'Eigene Begehung Nr.' : 'Personal ascent no.')
    const noteRow = screen.getByText('Am Ausstieg geholfen').closest('tr')!
    expect(noteRow).toHaveTextContent('Erika Berg')
    expect(noteRow).not.toHaveTextContent('Max Muster')
    expect(dialog).toHaveTextContent('Schönes Wetter')
    expect(dialog).toHaveTextContent('IV')
  })

  it('hides zero numbering, absent personal counters and the empty member-note column', async () => {
    renderAscent({ ...fx.begehungDetail, GEZ: 0, DU_TEXT: 'stale historical text' })
    const dialog = await screen.findByRole('dialog', { name: '2024-05-17' })
    expect(dialog).not.toHaveTextContent('Historische Wegbegehung')
    expect(dialog).not.toHaveTextContent('Eigene Begehung Nr.')
    expect(dialog).not.toHaveTextContent('Eigene Vorstiege')
    const table = within(dialog).getByRole('table', { name: 'Seilschaft' })
    expect(within(table).queryByRole('columnheader', { name: 'Notiz' })).toBeNull()
    expect(dialog).not.toHaveTextContent('stale historical text')
  })

  it('marks uncertain dates without text while retaining the original date', async () => {
    renderAscent({ ...fx.begehungDetail, DU: 'T', DU_TEXT: ' ' })
    expect(await screen.findByRole('dialog', { name: '2024-05-17 · ungenaues Datum' })).toBeInTheDocument()
  })

  it.each(['/begehungen?view=list&beg=501', '/begehungen/2024/05/17?beg=501'])('opens enriched detail from %s', async (url) => {
    mockApi({
      '/owner': fx.owner, '/personen': fx.personen, '/begehungen': fx.page(fx.begehungList),
      '/begehungen/tree': fx.begehungTree, '/begehungen/zeit/2024/5/17': fx.begehungDayDetail,
      '/begehungen/501': populated,
    })
    renderApp(url)
    const dialog = await screen.findByRole('dialog', { name: 'Sommer 1917' })
    expect(dialog).toHaveTextContent('Am Ausstieg geholfen')
  })

  it('opens enriched ascent metadata by navigating from route detail', async () => {
    mockApi({
      '/owner': fx.owner, '/personen': fx.personen, '/laender': fx.laender, '/regionen': fx.regionen,
      '/gebiete': fx.gebiete, '/grade_lookup': fx.grades, '/wege/tree': fx.wegTree, '/wege/7': fx.wegDetail,
      '/begehungen/tree': fx.begehungTree, '/begehungen/501': populated,
    })
    const { history } = renderApp('/wege?sel=weg:7')
    const table = await screen.findByRole('table', { name: 'Begehungen des Weges' })
    await userEvent.setup().click(within(table).getByText('2024-05-17'))
    const dialog = await screen.findByRole('dialog', { name: 'Sommer 1917' })
    expect(dialog).toHaveTextContent('Am Ausstieg geholfen')
    expect(currentUrl(history)).toContain('/begehungen?beg=501')
  })
})
