import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as fx from '../test/fixtures.ts'
import { requestUrl, testQueryClient } from '../test/render.tsx'
import { WegeTree } from './WegeTree.tsx'

afterEach(() => vi.unstubAllGlobals())

function setup(fail = false) {
  let reordered = false
  const spy = vi.fn<typeof fetch>(async (input) => {
    const request = input as Request
    const url = requestUrl(input)
    if (request.method === 'POST') {
      reordered = !fail
      return new Response(JSON.stringify(fail ? { detail: 'Order refused' } : { parent_id: 88, ordered_ids: [8, 7] }), { status: fail ? 422 : 200, headers: { 'Content-Type': 'application/json' } })
    }
    const data = fx.wegTree(url)
    if (reordered && data.level === 'wege' && Number(url.searchParams.get('parent_id')) === 88) data.items = data.items.toReversed()
    return new Response(JSON.stringify(data), { headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', spy)
  const select = vi.fn<() => void>()
  render(<QueryClientProvider client={testQueryClient()}><WegeTree filters={{}} selectedKey="weg:7" autoExpandedKeys={['land:34', 'region:1', 'gebiet:12', 'gipfel:88', 'gruppe:40', 'gipfel:89']} onSelectNode={select} /></QueryClientProvider>)
  return { spy, select }
}

describe('geographic drag-and-drop tree', () => {
  it('offers handles only for positioned nodes and preserves expansion and selection on handle clicks', async () => {
    const { select } = setup()
    const user = userEvent.setup()
    const tree = await screen.findByRole('treegrid')
    await screen.findByRole('button', { name: 'Westkante verschieben' })
    expect(screen.queryByRole('button', { name: 'Deutschland verschieben' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Gruppe am Falkenstein verschieben' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Westkante verschieben' }))
    expect(select).not.toHaveBeenCalled()
    expect(within(tree).getByText('Alter Weg').closest('[role="row"]')).toHaveAttribute('aria-selected', 'true')
    expect(within(tree).getByText('Schrammtorwächter').closest('[role="row"]')).toHaveAttribute('aria-expanded', 'true')
  })

  it.each([false, true])('reorders by keyboard with a relative sibling anchor; failure=%s', async (fail) => {
    const { spy, select } = setup(fail)
    const user = userEvent.setup()
    const handle = await screen.findByRole('button', { name: 'Westkante verschieben' })
    await user.click(handle)
    await user.keyboard('{Enter}')
    await user.keyboard('{ArrowUp}{Enter}')
    await waitFor(() => expect(spy.mock.calls.filter(([input]) => (input as Request).method === 'POST')).toHaveLength(1))
    const write = spy.mock.calls.find(([input]) => (input as Request).method === 'POST')![0] as Request
    expect(requestUrl(write).pathname).toBe('/api/wege/reorder')
    expect(await write.clone().json()).toEqual({ id: 8, anchor_id: 7, placement: 'before', parent_id: 88 })
    await screen.findByText(fail ? 'Order refused' : 'Reihenfolge gespeichert.')
    const tree = screen.getByRole('treegrid')
    const routeOrder = within(tree).getAllByRole('row').filter((row) => /Alter Weg|Westkante/.test(row.textContent ?? '')).map((row) => row.textContent)
    expect(routeOrder[0]).toContain(fail ? 'Alter Weg' : 'Westkante')
    expect(select).not.toHaveBeenCalled()
  })
})
