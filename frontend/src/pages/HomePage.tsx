import { useAuth } from '../auth/useAuth'

export function HomePage() {
  const { user, logout } = useAuth()
  return (
    <>
      <header className="topbar">
        <p className="product">Sales Intelligence</p>
        <span>{user?.email}</span>
        <button type="button" onClick={logout}>
          Log out
        </button>
      </header>
      <main className="home">
        <h1>No datasets yet</h1>
        <p>Uploading CSV and Excel files is the next part being built.</p>
      </main>
    </>
  )
}
