import { createRoot } from 'react-dom/client'
// Czcionki z paczki, nie z Google Fonts: działają bez internetu (zainstalowana aplikacja) i nikt nie widzi otwarć HUD-a.
// Pliki NNN.css mają podział na zakresy znaków, więc przeglądarka pobiera tylko latin i latin-ext (polskie litery).
import '@fontsource/orbitron/500.css'
import '@fontsource/orbitron/700.css'
import '@fontsource/rajdhani/400.css'
import '@fontsource/rajdhani/500.css'
import '@fontsource/rajdhani/600.css'
import '@fontsource/share-tech-mono/400.css'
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
