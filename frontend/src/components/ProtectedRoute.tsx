import type { ReactNode } from 'react'
import { Navigate } from 'react-router'
import { useAuth } from '../auth/useAuth'

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading, error } = useAuth()
  if (loading) return <p className="status">Loading…</p>
  if (error) {
    return (
      <p className="status" role="alert">
        {error.message}. Reload to try again.
      </p>
    )
  }
  return user ? children : <Navigate to="/login" replace />
}
