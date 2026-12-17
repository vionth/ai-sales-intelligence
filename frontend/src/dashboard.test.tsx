import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { me, stubApi } from './test-utils'

// Plotly needs a real canvas, so the drawing itself is checked in the browser.
vi.mock('./components/Chart', () => ({ default: () => <div data-testid="chart" /> }))

const dataset = {
  id: 7,
  filename: 'sales.csv',
  status: 'ready',
  row_count: 4,
  created_at: '2026-12-16T10:00:00Z',
  columns: ['Order Date', 'Sales'],
  preview: [],
  suggested_mapping: {},
  mapping: { order_date: 'Order Date', amount: 'Sales' },
  date_order: 'dmy',
  summary: null,
  unavailable: {},
}

const kpis = {
  revenue: 420,
  returns: -30,
  rows: 4,
  orders: null,
  average_order_value: null,
  customers: 2,
  date_from: '2026-01-01',
  date_to: '2026-03-06',
}

const charts = [
  {
    id: 'trend',
    title: 'Revenue by month',
    note: 'Mar 2026 is not complete: data runs to 6 Mar 2026',
    figure: { data: [], layout: {} },
    table: [{ label: 'Jan 2026', value: 150 }],
  },
]

beforeEach(() => localStorage.setItem('token', 't'))

describe('dashboard', () => {
  it('is reached from an imported dataset and shows its figures', async () => {
    stubApi({
      '/api/auth/me': me,
      '/api/datasets/7': () => Response.json(dataset),
      '/api/datasets/7/dashboard': () => Response.json(kpis),
      '/api/datasets/7/charts': () => Response.json(charts),
    })
    window.history.pushState({}, '', '/datasets/7')
    render(<App />)
    await userEvent.click(await screen.findByRole('link', { name: 'View dashboard' }))
    expect(await screen.findByText('420.00')).toBeInTheDocument()
    expect(screen.getByText('Customers').nextSibling).toHaveTextContent('2')
    expect(screen.queryByText('Orders')).not.toBeInTheDocument()
    expect(await screen.findByTestId('chart')).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '150.00' })).toBeInTheDocument()
    expect(screen.getByText(/not complete/)).toBeInTheDocument()
  })

  it('says when the data has not been imported', async () => {
    const refuse = () => Response.json({ detail: 'Import the data first' }, { status: 409 })
    stubApi({ '/api/auth/me': me, '/api/datasets/7/dashboard': refuse, '/api/datasets/7/charts': refuse })
    window.history.pushState({}, '', '/datasets/7/dashboard')
    render(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Import the data first')
  })

  it('shows new figures after the data is imported again', async () => {
    let revenue = 420
    const routes = {
      '/api/auth/me': me,
      '/api/datasets': () => Response.json([]),
      '/api/datasets/7': () => Response.json(dataset),
      '/api/datasets/7/dashboard': () => Response.json({ ...kpis, revenue }),
      '/api/datasets/7/charts': () => Response.json(charts),
      '/api/datasets/7/mapping': () => Response.json(dataset),
    }
    stubApi(routes)
    window.history.pushState({}, '', '/datasets/7/dashboard')
    render(<App />)
    await screen.findByText('420.00')
    await userEvent.click(screen.getByRole('link', { name: 'Back to the dataset' }))
    revenue = 999
    await userEvent.click(await screen.findByRole('button', { name: 'Import data' }))
    // Hold the next answer back, so only cached figures could appear.
    stubApi({ ...routes, '/api/datasets/7/dashboard': () => new Promise(() => {}) as never })
    await userEvent.click(screen.getByRole('link', { name: 'View dashboard' }))
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    expect(screen.queryByText('420.00')).not.toBeInTheDocument()
  })
})
