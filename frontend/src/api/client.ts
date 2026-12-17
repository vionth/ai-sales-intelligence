const TOKEN_KEY = 'token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const UNREACHABLE = 'Cannot reach the server'

async function send(path: string, options: RequestInit): Promise<Response> {
  const headers = new Headers(options.headers)
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (typeof options.body === 'string') headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(path, { ...options, headers })
  } catch {
    throw new ApiError(0, UNREACHABLE)
  }
  if (response.ok) return response

  const body = await response.json().catch(() => null)
  // A server error without our JSON body came from the proxy, not the API.
  const fallback = response.status >= 500 ? UNREACHABLE : 'Request failed'
  throw new ApiError(response.status, body?.detail ?? fallback)
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await send(path, options)
  return (await response.json().catch(() => null)) as T
}

/** Save a protected file. A plain link could not send the token. */
export async function apiDownload(path: string, filename: string): Promise<void> {
  const url = URL.createObjectURL(await (await send(path, {})).blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}
