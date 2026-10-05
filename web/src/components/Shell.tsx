import { Suspense } from 'react'
import { LogOut, Sprout } from 'lucide-react'
import { NavLink, Outlet, useSearchParams } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { globalSearch } from '../lib/filters'
import { routes } from '../routes'
import { Loading } from './EmptyState'

/**
 * Shell (Design System 7): 72 px nav rail on surface, active item on surfacePressed with a 4 px accent bar;
 * main area on ground, padding 30/34. Nav links carry the global filters so they persist across pages (FR-W02).
 */
export function Shell() {
  const { user, logout } = useAuth()
  const [sp] = useSearchParams()
  const search = globalSearch(sp)
  return (
    <div className="shell">
      <nav className="rail" aria-label="Main">
        <div className="rail-brand" title="CropCare officer portal"><Sprout size={28} strokeWidth={1.9} aria-hidden /></div>
        {routes.filter((r) => r.nav).map(({ path, nav }) => {
          const Icon = nav!.icon
          return (
            <NavLink key={path} to={{ pathname: path, search }} end={path === '/'}
              className={({ isActive }) => `rail-item${isActive ? ' active' : ''}`}>
              <Icon size={20} strokeWidth={1.9} aria-hidden />
              {nav!.label}
            </NavLink>
          )
        })}
        <div className="rail-spacer" />
        {user && <div className="rail-user" title={user.username}>{user.display_name}</div>}
        <button type="button" className="rail-item" onClick={() => void logout()}>
          <LogOut size={20} strokeWidth={1.9} aria-hidden />
          Log out
        </button>
      </nav>
      <main className="main">
        <Suspense fallback={<Loading />}>
          <Outlet />
        </Suspense>
      </main>
    </div>
  )
}
