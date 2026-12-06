import { createRoot } from 'react-dom/client'
import './hud.css'
import App from './App'

// Bez StrictMode: podwójne efekty w trybie deweloperskim rozwalają etykiety drei <Html> (React 19: unmount roota w trakcie renderu)
createRoot(document.getElementById('root')!).render(
  <App />,
)
