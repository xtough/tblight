import { QueryClientProvider } from '@tanstack/react-query'
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
} from '@tanstack/react-router'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useState } from 'react'
import { optInt } from '../domain/search.ts'
import { currentUrl, testQueryClient } from '../test/render.tsx'
import { DetailPanel, usePanelParam } from './DetailPanel.tsx'

function ListView() {
  const panel = usePanelParam('item')
  return (
    <>
      <button type="button" onClick={() => panel.open(7)}>
        Open 7
      </button>
      <DetailPanel isOpen={panel.id !== undefined} onClose={panel.close} title={`Item ${panel.id}`}>
        <p>Details of {panel.id}</p>
      </DetailPanel>
    </>
  )
}

function setup(url: string) {
  const root = createRootRoute({ component: Outlet })
  const list = createRoute({
    getParentRoute: () => root,
    path: '/list',
    validateSearch: (s: Record<string, unknown>) => ({ item: optInt(s.item), q: typeof s.q === 'string' ? s.q : undefined }),
    component: ListView,
  })
  const history = createMemoryHistory({ initialEntries: [url] })
  const router = createRouter({ routeTree: root.addChildren([list]), history })
  render(
    <QueryClientProvider client={testQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { history }
}

describe('DetailPanel bound to a search param', () => {
  it('opening adds a history entry and back closes it', async () => {
    const user = userEvent.setup()
    const { history } = setup('/list?q=abc')
    await user.click(await screen.findByRole('button', { name: 'Open 7' }))
    expect(await screen.findByRole('dialog')).toHaveTextContent('Details of 7')
    expect(currentUrl(history)).toBe('/list?q=abc&item=7')

    act(() => history.back())
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(currentUrl(history)).toBe('/list?q=abc')
  })

  it('a direct deep link opens the panel', async () => {
    setup('/list?item=42')
    expect(await screen.findByRole('dialog')).toHaveTextContent('Details of 42')
  })

  it('closing an opened panel goes back in history', async () => {
    const user = userEvent.setup()
    const { history } = setup('/list')
    await user.click(await screen.findByRole('button', { name: 'Open 7' }))
    await user.click(await screen.findByRole('button', { name: 'Schließen' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(currentUrl(history)).toBe('/list')
    expect(history.canGoBack()).toBe(false)
  })

  it('closing a deep-linked panel removes the param without leaving the app', async () => {
    const user = userEvent.setup()
    const { history } = setup('/list?q=x&item=42')
    await user.click(await screen.findByRole('button', { name: 'Schließen' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(currentUrl(history)).toBe('/list?q=x')
  })

  it('Escape closes the panel', async () => {
    const user = userEvent.setup()
    setup('/list?item=42')
    await screen.findByRole('dialog')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })
})

function stubMatchMedia(matches: boolean) {
  vi.stubGlobal('matchMedia', () => ({
    matches,
    media: '(min-width: 960px)',
    addEventListener: vi.fn<() => void>(),
    removeEventListener: vi.fn<() => void>(),
  }))
}

function Draft() {
  const [value, setValue] = useState('')
  return <label>Name<input value={value} onChange={(event) => setValue(event.target.value)} /></label>
}
function draftPanel() { return <DetailPanel isOpen editing mode="responsive" onClose={() => {}} title="Editor"><Draft /></DetailPanel> }

describe('DetailPanel inline and responsive modes', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders a non-modal aside in inline mode and calls onClose on close button click', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn<() => void>()
    render(
      <DetailPanel isOpen onClose={onClose} mode="inline" title="Schrammsteine" subtitle="Sächsische Schweiz">
        <p>Inline content</p>
      </DetailPanel>,
    )
    const aside = screen.getByRole('complementary', { name: 'Schrammsteine' })
    expect(aside).toHaveTextContent('Inline content')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Schließen' }))
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('renders inline on wide viewports and modal dialog on narrow viewports in responsive mode', () => {
    stubMatchMedia(true)
    const { rerender } = render(
      <DetailPanel isOpen onClose={() => {}} mode="responsive" title="Wide">
        <p>Body</p>
      </DetailPanel>,
    )
    expect(screen.getByRole('complementary', { name: 'Wide' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    stubMatchMedia(false)
    rerender(
      <DetailPanel isOpen onClose={() => {}} mode="responsive" title="Narrow">
        <p>Body</p>
      </DetailPanel>,
    )
    expect(screen.getByRole('dialog')).toHaveTextContent('Body')
  })

  it('preserves the editor instance and draft across the responsive boundary', async () => {
    const user = userEvent.setup()
    stubMatchMedia(true)
    const { rerender } = render(draftPanel())
    const input = screen.getByRole('textbox', { name: 'Name' })
    await user.type(input, 'Unsaved')
    expect(screen.getByRole('complementary')).toHaveAttribute('data-editing')
    stubMatchMedia(false)
    rerender(draftPanel())
    expect(screen.getByRole('dialog')).toContainElement(input)
    expect(screen.getByRole('textbox')).toBe(input)
    expect(input).toHaveValue('Unsaved')
    stubMatchMedia(true)
    rerender(draftPanel())
    expect(screen.getByRole('complementary')).toContainElement(input)
    expect(input).toHaveValue('Unsaved')
  })

  it('returns focus to the surviving panel title when editing finishes', async () => {
    const { rerender } = render(<DetailPanel isOpen editing mode="inline" title="Record" onClose={() => {}}><input aria-label="Draft" /></DetailPanel>)
    screen.getByRole('textbox').focus()
    rerender(<DetailPanel isOpen mode="inline" title="Record" onClose={() => {}}><p>Saved</p></DetailPanel>)
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Record' })).toHaveFocus())
  })
})
