import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import App from './App'
import { me, stubApi } from './test-utils'

const answer = {
  id: 1,
  question: 'How much did we sell?',
  sql: 'SELECT sum(amount) AS total FROM sales',
  explanation: 'The sum of all sales, returns included.',
  columns: ['total'],
  rows: [['1,500.50']],
  truncated: false,
}

beforeEach(() => {
  localStorage.setItem('token', 't')
  window.history.pushState({}, '', '/datasets/7/assistant')
})

async function ask() {
  await userEvent.type(await screen.findByLabelText('Your question'), answer.question)
  await userEvent.click(screen.getByRole('button', { name: 'Ask' }))
}

describe('assistant', () => {
  it('shows the answer, its figures and the query used', async () => {
    const fetchMock = stubApi({
      '/api/auth/me': me,
      '/api/datasets/7/chat': (init) =>
        init.method === 'POST' ? Response.json(answer, { status: 201 }) : Response.json([]),
    })
    render(<App />)
    await ask()
    expect(await screen.findByText(answer.explanation)).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '1,500.50' })).toBeInTheDocument()
    expect(screen.getByText(answer.sql)).toBeInTheDocument()
    expect(screen.getByLabelText('Your question')).toHaveValue('')
    const post = fetchMock.mock.calls.find(([, init]) => init.method === 'POST')!
    expect(JSON.parse(post[1].body as string)).toEqual({ question: answer.question })
  })

  it('keeps the question and says why when it cannot answer', async () => {
    stubApi({
      '/api/auth/me': me,
      '/api/datasets/7/chat': (init) =>
        init.method === 'POST'
          ? Response.json({ detail: 'The AI assistant is not set up' }, { status: 503 })
          : Response.json([]),
    })
    render(<App />)
    await ask()
    expect(await screen.findByRole('alert')).toHaveTextContent('not set up')
    expect(screen.getByLabelText('Your question')).toHaveValue(answer.question)
  })
})
