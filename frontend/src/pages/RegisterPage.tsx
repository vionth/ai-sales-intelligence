import { useAuth } from '../auth/useAuth'
import { AuthForm } from '../components/AuthForm'

export function RegisterPage() {
  const { register } = useAuth()
  return (
    <AuthForm
      title="Create account"
      submitLabel="Create account"
      passwordAutoComplete="new-password"
      passwordMinLength={8}
      onSubmit={register}
      alternative={{ text: 'Already registered?', to: '/login', label: 'Log in' }}
    />
  )
}
