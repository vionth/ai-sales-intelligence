import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from './App'

const user = { id: 1, email: 'asha@example.com' }

// Like the real API, /me only answers a request that carries the token.
const me = (init: RequestInit) =>
  new Headers(init.headers).get('Authorization') === 'Bearer t'
    ? Response.json(user)
    : Response.json({ detail: 'Not authenticated' }, { status: 401 })

function stubApi(routes: Record<string, (init: RequestInit) => Response>) {
  vi.stubGlobal('fetch', vi.fn(async (path: string, init: RequestInit) => routes[path](init)))
}

async function submit(button: string) {
  await userEvent.type(screen.getByLabelText('Email'), user.email)
  await userEvent.type(screen.getByLabelText('Password'), 'correct-horse-1')
  await userEvent.click(screen.getByRole('button', { name: button }))
}

describe('App', () => {
  it('shows the login page without a token', async () => {
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
  })

  it('shows the home page after logging in', async () => {
    stubApi({
      '/api/auth/login': () => Response.json({ access_token: 't', token_type: 'bearer' }),
      '/api/auth/me': me,
    })
    render(<App />)
    await submit('Log in')
    expect(await screen.findByText(user.email)).toBeInTheDocument()
    expect(localStorage.getItem('token')).toBe('t')
  })

  it('logs in straight after registering', async () => {
    stubApi({
      '/api/auth/register': () => Response.json(user, { status: 201 }),
      '/api/auth/login': () => Response.json({ access_token: 't', token_type: 'bearer' }),
      '/api/auth/me': me,
    })
    window.history.pushState({}, '', '/register')
    render(<App />)
    await submit('Create account')
    expect(await screen.findByText(user.email)).toBeInTheDocument()
  })

  it('says when the server cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')))
    render(<App />)
    await submit('Log in')
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server')
  })

  it('drops a rejected token and returns to login', async () => {
    localStorage.setItem('token', 'old')
    stubApi({ '/api/auth/me': () => Response.json({ detail: 'Not authenticated' }, { status: 401 }) })
    render(<App />)
    expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
    expect(localStorage.getItem('token')).toBeNull()
  })
})
