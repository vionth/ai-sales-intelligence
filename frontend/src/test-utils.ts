import { vi } from 'vitest'

export const user = { id: 1, email: 'asha@example.com' }

// Like the real API, /me only answers a request that carries the token.
export const me = (init: RequestInit) =>
  new Headers(init.headers).get('Authorization') === 'Bearer t'
    ? Response.json(user)
    : Response.json({ detail: 'Not authenticated' }, { status: 401 })

export function stubApi(routes: Record<string, (init: RequestInit) => Response>) {
  const fetchMock = vi.fn(async (path: string, init: RequestInit) => routes[path](init))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
