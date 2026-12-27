import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { Tagesnotiz } from '../api/types.ts'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import { testQueryClient } from '../test/render.tsx'
import { TagesnotizEditor } from './TagesnotizEditor.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderEditor(props: { datum: string; notes: Tagesnotiz[]; canEdit: boolean }, lang: 'de' | 'en' = 'de') {
  const qc = testQueryClient()
  return render(
    <QueryClientProvider client={qc}>
      <LocaleProvider initialLang={lang}>
        <TagesnotizEditor {...props} />
      </LocaleProvider>
    </QueryClientProvider>,
  )
}

describe('TagesnotizEditor', () => {
  it('hides edit controls when no logbook owner is resolved', () => {
    const { container } = renderEditor({ datum: '2024-05-17', notes: [], canEdit: false })
    expect(container).toBeEmptyDOMElement()
  })

  it('validates empty content and creates a new day note', async () => {
    const fetchMock = vi.fn<typeof fetch>(async () =>
      new Response(
        JSON.stringify({
          ID: 42,
          DATUM: '2024-05-17',
          NUTZER: 1,
          TITEL: 'Saisonstart',
          NOTIZ: 'Bester Fels',
          PRIVAT: 'T',
          DRUCKEN: 'F',
        }),
        { status: 201, headers: { 'Content-Type': 'application/json' } },
      ),
    )
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderEditor({ datum: '2024-05-17', notes: [], canEdit: true })

    await user.click(screen.getByRole('button', { name: 'Tagesnotiz hinzufügen' }))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Bitte Titel oder Notiztext eingeben.')
    expect(fetchMock).not.toHaveBeenCalled()

    await user.type(screen.getByLabelText('Titel'), 'Saisonstart')
    await user.type(screen.getByLabelText('Notiz'), 'Bester Fels')
    await user.click(screen.getByLabelText('Privat'))
    await user.click(screen.getByRole('button', { name: 'Speichern' }))

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    const [input, init] = fetchMock.mock.calls[0]!
    const reqUrl = new URL(input instanceof Request ? input.url : String(input), 'http://localhost')
    const method = input instanceof Request ? input.method : init?.method
    const rawBody = input instanceof Request ? await input.clone().text() : String(init?.body)
    expect(reqUrl.pathname).toBe('/api/tagesnotizen')
    expect(method).toBe('POST')
    expect(JSON.parse(rawBody)).toEqual({
      DATUM: '2024-05-17',
      TITEL: 'Saisonstart',
      NOTIZ: 'Bester Fels',
      PRIVAT: 'T',
    })
  })

  it('edits and deletes an existing note and surfaces backend error detail unchanged', async () => {
    const existing: Tagesnotiz = {
      ID: 7,
      DATUM: '2024-05-17',
      NUTZER: 1,
      TITEL: 'Alt',
      NOTIZ: 'Alter Text',
      PRIVAT: 'F',
      DRUCKEN: 'F',
    }
    const fetchMock = vi.fn<typeof fetch>(async (input, init) => {
      const method = input instanceof Request ? input.method : init?.method
      if (method === 'PUT') {
        return new Response(JSON.stringify({ detail: 'Schema read-only' }), {
          status: 503,
          headers: { 'Content-Type': 'application/json' },
        })
      }
      return new Response(JSON.stringify({ deleted: { TAGESNOTIZ: 1 } }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    })
    vi.stubGlobal('fetch', fetchMock)

    const user = userEvent.setup()
    renderEditor({ datum: '2024-05-17', notes: [existing], canEdit: true }, 'en')

    // Edit fails -> displays backend detail unchanged
    await user.click(screen.getByRole('button', { name: 'Edit' }))
    await user.clear(screen.getByLabelText('Title'))
    await user.type(screen.getByLabelText('Title'), 'Updated')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Schema read-only')

    await user.click(screen.getByRole('button', { name: 'Cancel' }))

    // Delete with confirmation
    await user.click(screen.getByRole('button', { name: 'Delete' }))
    expect(screen.getByText('Delete this day note?')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Delete' }))

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2))
    const [delInput, delInit] = fetchMock.mock.calls[1]!
    const delUrl = new URL(delInput instanceof Request ? delInput.url : String(delInput), 'http://localhost')
    const delMethod = delInput instanceof Request ? delInput.method : delInit?.method
    expect(delUrl.pathname).toBe('/api/tagesnotizen/7')
    expect(delMethod).toBe('DELETE')
  })
})
