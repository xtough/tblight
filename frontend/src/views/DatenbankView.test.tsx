import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { BackupRestoreResult, BackupStatus } from '../api/types.ts'
import { currentUrl, mockApi, renderApp } from '../test/render.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const STATUS_PRESENT: BackupStatus = {
  exists: true,
  filename: 'TB6.sqlite',
  size_bytes: 2 * 1024 * 1024,
  modified_at: '2026-12-26T12:00:00Z',
  tables: 47,
  counts: { gebiete: 231, gipfel: 1200, wege: 16261, begehungen: 3279 },
  writable_schema: true,
  previous: {
    exists: true,
    filename: 'TB6.sqlite.previous',
    size_bytes: 1024 * 1024,
    modified_at: '2026-12-25T10:00:00Z',
  },
}

const RESTORE_SUCCESS: BackupRestoreResult = {
  restored: true,
  input_format: 'zip',
  previous_backup_created: true,
  previous_backup_filename: 'TB6.sqlite.previous',
  tables: 47,
  counts: { gebiete: 10, gipfel: 45, wege: 320, begehungen: 88 },
  manifest_verified: true,
}

describe('DatenbankView', () => {
  it('navigates via the Database tab and displays active DB and .previous status in German and English', async () => {
    mockApi({ '/backup/status': STATUS_PRESENT })
    const user = userEvent.setup()
    const { history } = renderApp('/wege')

    await user.click(await screen.findByRole('link', { name: 'Datenbank' }))
    await waitFor(() => expect(currentUrl(history)).toBe('/datenbank'))
    expect(screen.getByRole('link', { name: 'Datenbank' })).toHaveAttribute('aria-current', 'page')
    expect(await screen.findByText('TB6.sqlite')).toBeInTheDocument()
    expect(screen.getByText(/16\.261 Wege/)).toBeInTheDocument()
    expect(screen.getByText(/TB6\.sqlite\.previous/)).toBeInTheDocument()

    // Switch to English at runtime
    await user.click(screen.getByRole('radio', { name: 'English' }))
    expect(screen.getByRole('link', { name: 'Database' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { level: 2, name: 'Database — Backup & Restore' })).toBeInTheDocument()
    expect(screen.getByText(/16,261 routes/)).toBeInTheDocument()
  })

  it('downloads .sqlite.zip and .sqlite backups without leaving /datenbank', async () => {
    const createObjectURL = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-backup')
    const revokeObjectURL = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    const fetchSpy = mockApi({
      '/backup/status': STATUS_PRESENT,
      '/backup': (url: URL) => {
        const fmt = url.searchParams.get('format')
        const filename = fmt === 'sqlite' ? 'TB6-backup-20261226.sqlite' : 'TB6-backup-20261226.sqlite.zip'
        return new Response(new Blob(['mock-bytes']), {
          status: 200,
          headers: { 'Content-Disposition': `attachment; filename="${filename}"` },
        })
      },
    })

    const user = userEvent.setup()
    const { history } = renderApp('/datenbank', { lang: 'en' })
    await screen.findByText('TB6.sqlite')

    await user.click(screen.getByRole('button', { name: 'Download .sqlite.zip (recommended)' }))
    await waitFor(() => expect(clickSpy).toHaveBeenCalledTimes(1))

    await user.click(screen.getByRole('button', { name: 'Download raw .sqlite' }))
    await waitFor(() => expect(clickSpy).toHaveBeenCalledTimes(2))

    expect(createObjectURL).toHaveBeenCalledTimes(2)
    expect(revokeObjectURL).toHaveBeenCalledTimes(2)
    expect(currentUrl(history)).toBe('/datenbank')
    expect(fetchSpy.mock.calls.some(([input]) => String(input) === '/api/backup?format=zip')).toBe(true)
    expect(fetchSpy.mock.calls.some(([input]) => String(input) === '/api/backup?format=sqlite')).toBe(true)
  })

  it('requires explicit confirmation before uploading, cancels safely, and invalidates queries on restore', async () => {
    const fetchSpy = mockApi({
      '/backup/status': STATUS_PRESENT,
      '/backup/restore': RESTORE_SUCCESS,
    })

    const user = userEvent.setup()
    const { queryClient } = renderApp('/datenbank', { lang: 'en' })
    const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries')
    await screen.findByText('TB6.sqlite')

    const file = new File(['mock-zip-data'], 'my-backup.sqlite.zip', { type: 'application/zip' })
    const input = screen.getByLabelText('Choose backup file (.sqlite / .sqlite.zip)')
    await user.upload(input, file)

    // File selection alone must NOT trigger upload
    expect(fetchSpy.mock.calls.some(([req]) => String(req).includes('/backup/restore'))).toBe(false)
    expect(screen.getByText(/my-backup\.sqlite\.zip/)).toBeInTheDocument()

    // Open confirmation dialog and cancel -> still no upload
    await user.click(screen.getByRole('button', { name: 'Replace database…' }))
    const dialog = await screen.findByRole('alertdialog')
    expect(within(dialog).getByText('Replace entire database?')).toBeInTheDocument()
    expect(within(dialog).getByText(/all personal ascents, rope teams, people, and notes/)).toBeInTheDocument()
    expect(within(dialog).getByText(/\.previous/)).toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument())
    expect(fetchSpy.mock.calls.some(([req]) => String(req).includes('/backup/restore'))).toBe(false)

    // Open confirmation dialog again and confirm -> uploads and invalidates all queries
    await user.click(screen.getByRole('button', { name: 'Replace database…' }))
    const confirmDialog = await screen.findByRole('alertdialog')
    await user.click(within(confirmDialog).getByRole('button', { name: 'Replace database now' }))

    await waitFor(() =>
      expect(screen.getByText(/Database restored successfully/)).toBeInTheDocument(),
    )
    expect(screen.getByText(/saved as TB6\.sqlite\.previous/)).toBeInTheDocument()
    expect(fetchSpy.mock.calls.some(([req]) => String(req) === '/api/backup/restore')).toBe(true)
    expect(invalidateSpy).toHaveBeenCalled()
  })

  it('displays backend validation error verbatim inside a localized message when restore fails', async () => {
    const backendDetail = 'SHA-256 checksum mismatch between manifest.json and archived SQLite database.'
    mockApi({
      '/backup/status': STATUS_PRESENT,
      '/backup/restore': () =>
        new Response(JSON.stringify({ detail: backendDetail }), {
          status: 422,
          headers: { 'Content-Type': 'application/json' },
        }),
    })

    const user = userEvent.setup()
    renderApp('/datenbank', { lang: 'de' })
    await screen.findByText('TB6.sqlite')

    const file = new File(['corrupt'], 'broken.sqlite.zip', { type: 'application/zip' })
    await user.upload(screen.getByLabelText('Sicherungsdatei auswählen (.sqlite / .sqlite.zip)'), file)
    await user.click(screen.getByRole('button', { name: 'Datenbank ersetzen…' }))
    const dialog = await screen.findByRole('alertdialog')
    await user.click(within(dialog).getByRole('button', { name: 'Datenbank jetzt ersetzen' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Wiederherstellung fehlgeschlagen')
    expect(alert).toHaveTextContent(backendDetail)
    // Workflow remains recoverable (replace button stays enabled for retry / new file)
    expect(screen.getByRole('button', { name: 'Datenbank ersetzen…' })).toBeEnabled()
  })
})
