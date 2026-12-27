import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client.ts'
import { LocaleProvider } from '../i18n/LocaleProvider.tsx'
import { mockApi, renderApp } from '../test/render.tsx'
import { Rating, RouteGrade } from './Badges.tsx'
import { Paginator } from './Paginator.tsx'
import { Empty, QueryView } from './StateViews.tsx'

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderEn(ui: ReactNode) {
  return render(<LocaleProvider initialLang="en">{ui}</LocaleProvider>)
}

describe('Paginator', () => {
  it('renders nothing for a single page', () => {
    const { container } = render(<Paginator total={20} page={1} pageSize={50} onPage={() => {}} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('shows total, the page window and the current page', () => {
    render(<Paginator total={1000} page={5} pageSize={50} onPage={() => {}} />)
    expect(screen.getByText('1.000 Einträge')).toBeInTheDocument()
    expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual(['‹', '3', '4', '5', '6', '7', '›'])
    expect(screen.getByRole('button', { name: '5' })).toHaveAttribute('aria-current', 'page')
  })

  it('calls onPage and disables prev on the first page', async () => {
    const onPage = vi.fn<(page: number) => void>()
    const user = userEvent.setup()
    render(<Paginator total={120} page={1} pageSize={50} onPage={onPage} />)
    expect(screen.getByRole('button', { name: 'Vorherige Seite' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Nächste Seite' }))
    await user.click(screen.getByRole('button', { name: '3' }))
    expect(onPage.mock.calls).toEqual([[2], [3]])
  })
})

describe('metadata rating', () => {
  it('shows a valid zero rating with its stored hint and hides missing ratings', () => {
    const { rerender, container } = render(<Rating value={0} hint="Kinder möglich" />)
    expect(screen.getByTitle('Kinder möglich')).toHaveTextContent('~')
    rerender(<Rating value={undefined} />)
    expect(container).toBeEmptyDOMElement()
    rerender(<Rating value={3} />)
    expect(container).toHaveTextContent('★★★')
  })
})

describe('QueryView and state views', () => {
  const base = { data: undefined, error: null, isPending: false, isError: false, refetch: () => {} }

  it('shows a loading indicator while pending', () => {
    render(<QueryView query={{ ...base, isPending: true }}>{() => 'data'}</QueryView>)
    expect(screen.getByText('Lade…')).toBeInTheDocument()
  })

  it('shows an error with retry and calls refetch', async () => {
    const refetch = vi.fn<() => void>()
    const user = userEvent.setup()
    render(
      <QueryView query={{ ...base, isError: true, error: new ApiError(500, 'boom'), refetch }}>{() => 'data'}</QueryView>,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Serverfehler 500: boom')
    await user.click(screen.getByRole('button', { name: 'Erneut versuchen' }))
    expect(refetch).toHaveBeenCalledOnce()
  })

  it('describes network errors', () => {
    render(<QueryView query={{ ...base, isError: true, error: new TypeError('Failed to fetch') }}>{() => 'x'}</QueryView>)
    expect(screen.getByRole('alert')).toHaveTextContent('Verbindungsfehler: Failed to fetch')
  })

  it('renders data once available', () => {
    render(<QueryView query={{ ...base, data: [1, 2] }}>{(d) => `items: ${d.length}`}</QueryView>)
    expect(screen.getByText('items: 2')).toBeInTheDocument()
  })

  it('renders an explicit empty state', () => {
    render(<Empty>Keine Gebiete gefunden.</Empty>)
    expect(screen.getByText('Keine Gebiete gefunden.')).toBeInTheDocument()
  })
})

describe('shared components in English', () => {
  const base = { data: undefined, error: null, isPending: false, isError: false, refetch: () => {} }

  it('localizes loading and the retry button, keeping the backend detail verbatim', () => {
    renderEn(<QueryView query={{ ...base, isError: true, error: new ApiError(500, 'Datenbank gesperrt') }}>{() => 'x'}</QueryView>)
    expect(screen.getByRole('alert')).toHaveTextContent('Data could not be loaded (Server error 500: Datenbank gesperrt).')
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })

  it('localizes network errors and loading', () => {
    const { unmount } = renderEn(<QueryView query={{ ...base, isError: true, error: new TypeError('Failed to fetch') }}>{() => 'x'}</QueryView>)
    expect(screen.getByRole('alert')).toHaveTextContent('Connection error: Failed to fetch')
    unmount()
    renderEn(<QueryView query={{ ...base, isPending: true }}>{() => 'x'}</QueryView>)
    expect(screen.getByText('Loading…')).toBeInTheDocument()
  })

  it('localizes the paginator', () => {
    renderEn(<Paginator total={1200} page={2} pageSize={50} onPage={() => {}} />)
    expect(screen.getByRole('navigation', { name: 'Pages' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Next page' })).toBeEnabled()
    expect(screen.getByText('1,200 entries')).toBeInTheDocument()
  })

  it('shows the not-found page in English', async () => {
    mockApi({})
    renderApp('/nirgendwo', { lang: 'en' })
    expect(await screen.findByText('Page not found.')).toBeInTheDocument()
  })
})

describe('RouteGrade', () => {
  it('renders jump + base grade, standalone jump grade, and bracketed original grade without duplicates', () => {
    const { rerender, container } = render(<RouteGrade grdx={2} text="II" grdspText="2" />)
    expect(container).toHaveTextContent('2 / II')

    rerender(<RouteGrade grdx={0} text={null} grdspText="3" />)
    expect(container).toHaveTextContent('3')

    rerender(<RouteGrade grdx={5} text="IV" grdo="4-" />)
    expect(container).toHaveTextContent('IV [4-]')

    rerender(<RouteGrade grdx={5} text="IV" grdo="IV" />)
    expect(container).toHaveTextContent('IV')
    expect(container).not.toHaveTextContent('[IV]')

    rerender(<RouteGrade grdx={0} text={null} grdo="6a" />)
    expect(container).toHaveTextContent('6a')

    rerender(<RouteGrade grdx={0} text={null} />)
    expect(container).toHaveTextContent('–')
  })
})
