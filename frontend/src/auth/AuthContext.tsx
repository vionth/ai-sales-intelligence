import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { ApiError, apiFetch, tokenStore } from '../api/client'
import { AuthContext, type Auth, type User } from './useAuth'

const ME = ['me']

async function fetchMe(): Promise<User | null> {
  try {
    return await apiFetch<User>('/api/auth/me')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      tokenStore.clear()
      return null
    }
    throw error
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [signedIn, setSignedIn] = useState(() => tokenStore.get() !== null)
  const me = useQuery({ queryKey: ME, queryFn: fetchMe, enabled: signedIn })

  async function login(email: string, password: string) {
    const { access_token } = await apiFetch<{ access_token: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    tokenStore.set(access_token)
    await queryClient.fetchQuery({ queryKey: ME, queryFn: fetchMe, staleTime: 0 })
    setSignedIn(true)
  }

  async function register(email: string, password: string) {
    await apiFetch('/api/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) })
    await login(email, password)
  }

  function logout() {
    tokenStore.clear()
    setSignedIn(false)
    queryClient.removeQueries()
  }

  const value: Auth = {
    user: signedIn ? (me.data ?? null) : null,
    loading: signedIn && me.isPending,
    error: signedIn ? me.error : null,
    login,
    register,
    logout,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
