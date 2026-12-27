import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { testQueryClient } from '../test/render.tsx'
import { OrderedTable } from './OrderedTable.tsx'

afterEach(() => vi.unstubAllGlobals())

describe('ordered sibling table', () => {
  it('uses a single relative anchor among visible siblings without submitting a page permutation or navigating', async () => {
    const spy = vi.fn<typeof fetch>(async () => new Response(JSON.stringify({ ordered_ids: [2, 1, 99] }), { headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', spy)
    const action = vi.fn<() => void>()
    const rows = [{ id: 1, name: 'First', parent: 5 }, { id: 2, name: 'Second', parent: 5 }, { id: 3, name: 'Other parent', parent: 6 }]
    render(<QueryClientProvider client={testQueryClient()}><OrderedTable rows={rows} rowKey={(row) => row.id} position={(row) => ({ entity: 'wege', id: row.id, parentId: row.parent })} textValue={(row) => row.name} columns={[{ header: 'Name', cell: (row) => row.name }]} label="Routes" onRowClick={action} /></QueryClientProvider>)
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Second verschieben' }))
    expect(action).not.toHaveBeenCalled()
    await user.keyboard('{Enter}')
    expect(screen.queryByRole('button', { name: /Insert.*Other parent/ })).not.toBeInTheDocument()
    await user.keyboard('{ArrowUp}{Enter}')
    await waitFor(() => expect(spy).toHaveBeenCalledOnce())
    expect(await (spy.mock.calls[0]![0] as Request).clone().json()).toEqual({ id: 2, anchor_id: 1, placement: 'before', parent_id: 5 })
    await screen.findByText('Reihenfolge gespeichert.')
    expect(action).not.toHaveBeenCalled()
    const grid = screen.getByRole('grid', { name: 'Routes' })
    expect(within(grid).getAllByRole('row')[1]).toHaveTextContent('First')
    await user.click(within(grid).getByText('Other parent'))
    expect(action).toHaveBeenCalledOnce()
  })
})
