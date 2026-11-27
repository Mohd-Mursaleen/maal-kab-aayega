import { useEffect, useState } from 'react'

export default function App() {
  const [health, setHealth] = useState(null)

  useEffect(() => {
    const controller = new AbortController()

    fetch('/api/health', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Health check failed')
        return response.json()
      })
      .then(setHealth)
      .catch(() => {
        // Keep the product page available if the backend is still starting.
      })

    return () => controller.abort()
  }, [])

  return (
    <main className="app">
      <h1>Maal Kab Aayega</h1>
      <p>Factory PO tracking from WhatsApp voice notes</p>
      {health?.demo_mode && (
        <span className="badge" role="status">demo mode (no API key)</span>
      )}
    </main>
  )
}
