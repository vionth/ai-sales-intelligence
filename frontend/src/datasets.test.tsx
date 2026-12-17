import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { me, stubApi } from './test-utils'

const uploaded = {
  id: 7,
  filename: 'sales.csv',
  status: 'uploaded',
  row_count: 3,
  created_at: '2026-12-16T10:00:00Z',
  columns: ['Order Date', 'Sales', 'Buyer'],
  preview: [{ 'Order Date': '05/01/2026', Sales: '10', Buyer: 'Ravi' }],
  suggested_mapping: { order_date: 'Order Date', amount: 'Sales' },
  mapping: null,
  date_order: 'dmy',
  summary: null,
  unavailable: {},
}

const imported = {
  ...uploaded,
  status: 'ready',
  mapping: uploaded.suggested_mapping,
  summary: {
    rows_read: 3,
    rows_imported: 2,
    removed: { empty: 0, total_row: 0, duplicate: 0, bad_date: 1, bad_amount: 0 },
    duplicates_kept: 0,
    negative_amounts: 0,
  },
  unavailable: { churn: 'No customer column was chosen' },
}

beforeEach(() => localStorage.setItem('token', 't'))

describe('datasets', () => {
  it('uploads a file and opens its column mapping', async () => {
    const fetchMock = stubApi({
      '/api/auth/me': me,
      '/api/datasets': (init) =>
        init.method === 'POST' ? Response.json(uploaded, { status: 201 }) : Response.json([]),
      '/api/datasets/7': () => Response.json(uploaded),
    })
    render(<App />)
    await userEvent.upload(await screen.findByLabelText('Sales file'), new File(['a'], 'sales.csv'))
    expect(await screen.findByRole('heading', { name: 'sales.csv' })).toBeInTheDocument()
    expect(screen.getByLabelText('Amount')).toHaveValue('Sales')
    const post = fetchMock.mock.calls.find(([, init]) => init.method === 'POST')!
    expect((post[1].body as FormData).get('file')).toBeInstanceOf(File)
  })

  it('imports with the chosen columns and reports what was removed', async () => {
    const fetchMock = stubApi({
      '/api/auth/me': me,
      '/api/datasets': () => Response.json([]),
      '/api/datasets/7': () => Response.json(uploaded),
      '/api/datasets/7/mapping': () => Response.json(imported),
    })
    window.history.pushState({}, '', '/datasets/7')
    render(<App />)
    await userEvent.selectOptions(await screen.findByLabelText('Customer'), 'Buyer')
    await userEvent.click(screen.getByRole('button', { name: 'Import data' }))
    expect(await screen.findByText('2 of 3 rows imported')).toBeInTheDocument()
    expect(screen.getByText('1 row removed: unreadable date')).toBeInTheDocument()
    expect(screen.getByText('churn: No customer column was chosen')).toBeInTheDocument()
    const call = fetchMock.mock.calls.find(([path]) => path === '/api/datasets/7/mapping')!
    expect(JSON.parse(call[1].body as string)).toEqual({
      mapping: { order_date: 'Order Date', amount: 'Sales', customer_id: 'Buyer' },
      date_order: 'dmy',
    })
  })

  it('returns to login when the session expires during use', async () => {
    stubApi({
      '/api/auth/me': me,
      '/api/datasets': () => Response.json([]),
      '/api/datasets/7': () => Response.json(uploaded),
      '/api/datasets/7/mapping': () => Response.json({ detail: 'Not authenticated' }, { status: 401 }),
    })
    window.history.pushState({}, '', '/datasets/7')
    render(<App />)
    const button = await screen.findByRole('button', { name: 'Import data' })
    stubApi({
      '/api/auth/me': () => Response.json({ detail: 'Not authenticated' }, { status: 401 }),
      '/api/datasets/7/mapping': () => Response.json({ detail: 'Not authenticated' }, { status: 401 }),
    })
    await userEvent.click(button)
    expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
  })

  it('offers only the analyses this file supports', async () => {
    stubApi({ '/api/auth/me': me, '/api/datasets/7': () => Response.json(imported) })
    window.history.pushState({}, '', '/datasets/7')
    render(<App />)
    expect(await screen.findByRole('link', { name: 'Sales forecast' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Unusual sales' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Customer segments' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Churn risk' })).not.toBeInTheDocument()
  })

  it('downloads a report with the session token', async () => {
    const fetchMock = stubApi({
      '/api/auth/me': me,
      '/api/datasets/7': () => Response.json(imported),
      '/api/datasets/7/report?format=pdf': () => new Response('%PDF'),
    })
    URL.createObjectURL = vi.fn(() => 'blob:report')
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    window.history.pushState({}, '', '/datasets/7')
    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: 'Download PDF report' }))
    await vi.waitFor(() => expect(click).toHaveBeenCalled())
    const [, init] = fetchMock.mock.calls.find(([path]) => path === '/api/datasets/7/report?format=pdf')!
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer t')
    click.mockRestore()
  })
})
