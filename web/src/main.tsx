import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { installTheme } from './theme'
import './styles.css'
import App from './App.tsx'

installTheme()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
