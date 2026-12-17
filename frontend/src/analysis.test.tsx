import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { me, stubApi } from './test-utils'

vi.mock('./components/Chart', () => ({ default: () => <div data-testid="chart" /> }))

const run = {
  id: 1,
  type: 'forecast',
  created_at: '2026-12-17T10:00:00Z',
  report: {
    summary: ['Linear regression was the most accurate model.'],
    charts: [{ id: 'forecast', title: 'Revenue forecast by month', note: null, figure: { data: [], layout: {} }, table: [] }],
    tables: [{ title: 'Forecast', columns: ['Month', 'Forecast'], rows: [['Jan 2027', '420.00']] }],
  },
}

beforeEach(() => {
  localStorage.setItem('token', 't')
  window.history.pushState({}, '', '/datasets/7/analyses/forecast')
})

describe('analysis page', () => {
  it('runs the analysis and shows its report', async () => {
    stubApi({
      '/api/auth/me': me,
      '/api/datasets/7/analyses/forecast': (init) =>
        init.method === 'POST' ? Response.json(run, { status: 201 }) : Response.json(null),
    })
    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: 'Run sales forecast' }))
    expect(await screen.findByText(run.report.summary[0])).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: 'Jan 2027' })).toBeInTheDocument()
    expect(await screen.findByTestId('chart')).toBeInTheDocument()
  })

  it('shows why an analysis cannot run', async () => {
    stubApi({
      '/api/auth/me': me,
      '/api/datasets/7/analyses/forecast': (init) =>
        init.method === 'POST'
          ? Response.json({ detail: 'Forecasting needs more history' }, { status: 422 })
          : Response.json(null),
    })
    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: 'Run sales forecast' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('needs more history')
  })
})
