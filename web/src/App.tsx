import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AuthProvider, RequireAuth } from './components/Auth'
import { Shell } from './components/Shell'
import { TaxonomyProvider } from './components/TaxonomyProvider'
import Login from './pages/Login'
import NotFound from './pages/NotFound'
import { routes } from './routes'

// BrowserRouter basename "/portal" (TDD 11); FastAPI returns index.html for unknown /portal/* paths.
const basename = import.meta.env.BASE_URL.replace(/\/$/, '')

export default function App() {
  return (
    <BrowserRouter basename={basename}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<RequireAuth><TaxonomyProvider><Shell /></TaxonomyProvider></RequireAuth>}>
            {routes.map(({ path, Component }) => <Route key={path} path={path} element={<Component />} />)}
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
