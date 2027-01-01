import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { EditorForm, EditorSection, rejectEditorField } from './EditorForm.tsx'

describe('compact editor sections and validation', () => {
  it('keeps fields mounted and validates a collapsed number before save', async () => {
    const user = userEvent.setup()
    const save = vi.fn<() => void>()
    render(<EditorForm onSubmit={save}>
      <EditorSection title="Secondary"><label>Count<input type="number" min={1} defaultValue={-2} /></label></EditorSection>
      <button type="submit">Save</button>
    </EditorForm>)
    expect(screen.queryByRole('spinbutton')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByRole('spinbutton', { name: 'Count' })).toHaveFocus()
    expect(screen.getByRole('spinbutton')).toHaveAccessibleDescription('Bitte eine gültige Zahl eingeben.')
    expect(save).not.toHaveBeenCalled()
    await user.clear(screen.getByRole('spinbutton'))
    await user.type(screen.getByRole('spinbutton'), '2')
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(save).toHaveBeenCalledOnce()
  })

  it('reveals domain validation and retains drafts across independently opened sections', async () => {
    const user = userEvent.setup()
    render(<EditorForm onSubmit={(event) => rejectEditorField(event.currentTarget, 'date', 'Invalid date')}>
      <EditorSection title="First"><label>Date<input name="date" defaultValue="draft" /></label></EditorSection>
      <EditorSection title="Second"><label>Note<input defaultValue="retained" /></label></EditorSection>
      <button type="submit">Save</button>
    </EditorForm>)
    await user.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByRole('textbox', { name: 'Date' })).toHaveFocus()
    expect(screen.getByRole('alert')).toHaveTextContent('Invalid date')
    screen.getByRole('button', { name: 'Second' }).focus()
    await user.keyboard('{Enter}')
    expect(screen.getByRole('textbox', { name: 'Note' })).toHaveValue('retained')
    expect(screen.getByRole('textbox', { name: 'Date' })).toHaveValue('draft')
    await user.click(screen.getByRole('button', { name: 'First' }))
    await user.click(screen.getByRole('button', { name: 'First' }))
    await waitFor(() => expect(screen.getByRole('textbox', { name: 'Date' })).toHaveValue('draft'))
  })
})
