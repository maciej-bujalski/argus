import { createRoot } from 'react-dom/client'
import './hud.css'
import App from './App'

// Bez StrictMode: podwójne efekty w trybie deweloperskim rozwalają etykiety drei <Html> (React 19: unmount roota w trakcie renderu)
createRoot(document.getElementById('root')!).render(
  <App />,
)

// Instalacja jako aplikacja (telefon, tablet): tylko zbudowany HUD i tylko przez HTTPS albo na tym komputerze
if (import.meta.env.PROD && 'serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => { void navigator.serviceWorker.register('/sw.js') })
}
