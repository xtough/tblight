import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client.ts'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import { DeleteControl, EditorActions, EditorError } from './EditControls.tsx'

describe('shared editor controls', () => {
  it('submits only on save and preserves the draft when cancelled or an error is shown', async () => {
    const user = userEvent.setup()
    const save = vi.fn<() => void>()
    const cancel = vi.fn<() => void>()
    render(<form onSubmit={(e) => { e.preventDefault(); save() }}>
      <input aria-label="Draft" defaultValue="Keep" />
      <EditorError error={new Error('Network')} />
      <EditorActions isPending={false} onCancel={cancel} />
    </form>)
    expect(screen.getByRole('alert')).toHaveTextContent('Network')
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(cancel).toHaveBeenCalledOnce()
    expect(save).not.toHaveBeenCalled()
    expect(screen.getByRole('textbox')).toHaveValue('Keep')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(save).toHaveBeenCalledOnce()
  })

  it('disables save and cancellation during persistence', () => {
    render(<EditorActions isPending onCancel={vi.fn<() => void>()} />)
    expect(screen.getByRole('button', { name: 'Speichere…' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Abbrechen' })).toBeDisabled()
  })

  it('localizes number errors without translating backend details', () => {
    const { rerender } = render(<LocaleProvider initialLang="en"><EditorError error={new RangeError('invalidNumber')} /></LocaleProvider>)
    expect(screen.getByRole('alert')).toHaveTextContent('Please enter a valid number.')
    rerender(<LocaleProvider initialLang="en"><EditorError error={new ApiError(422, 'Ungültige Referenz')} /></LocaleProvider>)
    expect(screen.getByRole('alert')).toHaveTextContent('Ungültige Referenz')
  })
})

describe('recoverable two-step deletion', () => {
  it('requires initial confirmation and cancellation makes no request', async () => {
    const user = userEvent.setup()
    const remove = vi.fn<(force: boolean) => Promise<unknown>>(async () => ({}))
    render(<DeleteControl name="Summit" onDelete={remove} onDeleted={vi.fn<() => void>()} />)
    await user.click(screen.getByRole('button', { name: 'Löschen' }))
    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveTextContent('Summit')
    expect(remove).not.toHaveBeenCalled()
    await user.click(within(dialog).getByRole('button', { name: 'Abbrechen' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(remove).not.toHaveBeenCalled()
  })

  it('requires a separate dependency confirmation and supports explicit retry after failure', async () => {
    const user = userEvent.setup()
    const remove = vi.fn<(force: boolean) => Promise<unknown>>()
      .mockRejectedValueOnce(new ApiError(409, { dependents: { WEGE: 2, SEILSCHAFT: 3 } }))
      .mockRejectedValueOnce(new Error('Network'))
      .mockResolvedValueOnce({})
    const deleted = vi.fn<() => void>()
    render(<DeleteControl name="Summit" onDelete={remove} onDeleted={deleted} />)
    await user.click(screen.getByRole('button', { name: 'Löschen' }))
    await user.click(await screen.findByRole('button', { name: 'Löschen bestätigen' }))
    expect(remove).toHaveBeenNthCalledWith(1, false)
    expect(await screen.findByText('SEILSCHAFT')).toBeInTheDocument()
    expect(remove).toHaveBeenCalledTimes(1)
    await user.click(screen.getByRole('button', { name: 'Abhängige Daten mitlöschen' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Network')
    expect(deleted).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Abhängige Daten mitlöschen' }))
    await waitFor(() => expect(deleted).toHaveBeenCalledOnce())
    expect(remove.mock.calls).toEqual([[false], [true], [true]])
  })

  it('never forces protected dependencies', async () => {
    const user = userEvent.setup()
    const remove = vi.fn<(force: boolean) => Promise<unknown>>(async () => { throw new ApiError(409, { dependents: { EXTRA: 1 }, blocked: true }) })
    render(<DeleteControl name="Area" onDelete={remove} onDeleted={vi.fn<() => void>()} />)
    await user.click(screen.getByRole('button', { name: 'Löschen' }))
    await user.click(await screen.findByRole('button', { name: 'Löschen bestätigen' }))
    expect(await screen.findByText(/Erzwingen ist nicht möglich/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Abhängige Daten mitlöschen' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Abbrechen' }))
    expect(remove).toHaveBeenCalledOnce()
  })

  it('prevents dismissal while a request is pending', async () => {
    const user = userEvent.setup()
    let finish: (() => void) | undefined
    const remove = vi.fn<(force: boolean) => Promise<unknown>>(() => new Promise<void>((resolve) => { finish = resolve }))
    const deleted = vi.fn<() => void>()
    render(<DeleteControl name="Area" onDelete={remove} onDeleted={deleted} />)
    await user.click(screen.getByRole('button', { name: 'Löschen' }))
    await user.click(await screen.findByRole('button', { name: 'Löschen bestätigen' }))
    expect(await screen.findByRole('button', { name: 'Lösche…' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Abbrechen' })).toBeDisabled()
    await user.keyboard('{Escape}')
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await act(async () => { finish?.() })
    await waitFor(() => expect(deleted).toHaveBeenCalledOnce())
  })

  it('provides English confirmations', async () => {
    const user = userEvent.setup()
    render(<LocaleProvider initialLang="en"><DeleteControl name="Route" onDelete={vi.fn<(force: boolean) => Promise<unknown>>(async () => ({}))} onDeleted={vi.fn<() => void>()} /></LocaleProvider>)
    await user.click(screen.getByRole('button', { name: 'Delete' }))
    expect(await screen.findByRole('dialog', { name: 'Delete record?' })).toHaveTextContent('Really delete “Route”?')
  })
})
