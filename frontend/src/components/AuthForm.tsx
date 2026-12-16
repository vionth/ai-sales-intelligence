import { useState, type FormEvent } from 'react'
import { Link, Navigate } from 'react-router'
import { useAuth } from '../auth/useAuth'

type Props = {
  title: string
  submitLabel: string
  passwordAutoComplete: 'current-password' | 'new-password'
  passwordMinLength?: number
  onSubmit: (email: string, password: string) => Promise<void>
  alternative: { text: string; to: string; label: string }
}

export function AuthForm(props: Props) {
  const { user } = useAuth()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to="/" replace />

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setError('')
    setBusy(true)
    try {
      await props.onSubmit(String(data.get('email')), String(data.get('password')))
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth">
      <aside className="intro">
        <p className="product">Sales Intelligence</p>
        <p>Upload your sales data, see what is selling, and forecast what comes next.</p>
      </aside>
      <section className="panel">
        <form onSubmit={handleSubmit}>
          <h1>{props.title}</h1>
          <label>
            Email
            <input name="email" type="email" autoComplete="email" required />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={props.passwordAutoComplete}
              minLength={props.passwordMinLength}
              maxLength={128}
              required
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button type="submit" disabled={busy}>
            {props.submitLabel}
          </button>
          <p>
            {props.alternative.text} <Link to={props.alternative.to}>{props.alternative.label}</Link>
          </p>
        </form>
      </section>
    </main>
  )
}
