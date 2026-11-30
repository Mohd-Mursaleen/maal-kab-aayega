import { createRoot } from 'react-dom/client'
import App from './App.jsx'
// Workshop owns its styles; legacy film CSS is intentionally not loaded.

createRoot(document.getElementById('root')).render(<App />)
