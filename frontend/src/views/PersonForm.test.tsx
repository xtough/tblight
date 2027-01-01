import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { PersonInput } from '../api/types.ts'
import { PersonForm } from './PersonDetailPanel.tsx'

describe('compact person form', () => {
  it('focuses invalid fields and preserves the draft until a valid save', async () => {
    const user = userEvent.setup()
    const save = vi.fn<(payload: PersonInput, acceptChanges: () => void) => void>()
    render(<PersonForm initial={{ VORNAME: '', NAME: '', SPITZNAME: '', GEB: '', GEST: '', PRIOR: '', NOTIZ: '' }} isPending={false} error={null} onSubmit={save} onCancel={() => {}} />)
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(screen.getByRole('textbox', { name: 'Vorname' })).toHaveFocus()
    await user.type(screen.getByRole('textbox', { name: 'Vorname' }), 'Ada')
    await user.type(screen.getByRole('spinbutton', { name: 'Priorität' }), '1.5')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(screen.getByRole('spinbutton')).toHaveFocus()
    expect(save).not.toHaveBeenCalled()
    expect(screen.getByRole('textbox', { name: 'Vorname' })).toHaveValue('Ada')
    await user.clear(screen.getByRole('spinbutton'))
    await user.type(screen.getByRole('spinbutton'), '0')
    await user.click(screen.getByRole('button', { name: 'Speichern' }))
    expect(save.mock.calls[0]?.[0]).toMatchObject({ VORNAME: 'Ada', PRIOR: 0 })
  })
})
