import { describe, expect, it, vi } from 'vitest'
import { ApiError, apiFetch } from './client'

describe('apiFetch', () => {
  it('says the server cannot be reached when fetch fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')))
    await expect(apiFetch('/api/health')).rejects.toEqual(new ApiError(0, 'Cannot reach the server'))
  })

  it('treats an unreachable backend behind the proxy the same way', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 502 })))
    await expect(apiFetch('/api/health')).rejects.toMatchObject({ message: 'Cannot reach the server' })
  })

  it("throws the server's message and status", async () => {
    const response = Response.json({ detail: 'Email already registered' }, { status: 409 })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response))
    await expect(apiFetch('/api/auth/register')).rejects.toMatchObject({
      status: 409,
      message: 'Email already registered',
    })
  })
})
