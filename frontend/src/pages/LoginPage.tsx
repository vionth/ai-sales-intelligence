import { useAuth } from '../auth/useAuth'
import { AuthForm } from '../components/AuthForm'

export function LoginPage() {
  const { login } = useAuth()
  return (
    <AuthForm
      title="Log in"
      submitLabel="Log in"
      passwordAutoComplete="current-password"
      onSubmit={login}
      alternative={{ text: 'New here?', to: '/register', label: 'Create an account' }}
    />
  )
}
