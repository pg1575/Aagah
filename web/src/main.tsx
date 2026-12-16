import { StrictMode, Suspense, lazy } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, Link, RouterProvider } from 'react-router-dom'
import { registerSW } from 'virtual:pwa-register'
import { startCheckinSync } from './lib/offline'
import './styles.css'
import { AppProvider } from './lib/app'
import { Loading, Page } from './components/Layout'
import Home from './pages/Home'

const Destination = lazy(() => import('./pages/Destination'))
const Explore = lazy(() => import('./pages/Explore'))
const Plan = lazy(() => import('./pages/Plan'))
const Trips = lazy(() => import('./pages/Trips'))
const Trip = lazy(() => import('./pages/Trip'))
const Kit = lazy(() => import('./pages/Kit'))
const Shared = lazy(() => import('./pages/Shared'))
const Sos = lazy(() => import('./pages/Sos'))
const Alerts = lazy(() => import('./pages/Alerts'))
const Account = lazy(() => import('./pages/Account'))
const SignIn = lazy(() => import('./pages/Account').then((m) => ({ default: m.SignIn })))
const About = lazy(() => import('./pages/About'))
const Admin = lazy(() => import('./pages/Admin'))

function NotFound() {
  return <Page title="Not found" narrow><h1>Page not found</h1><p style={{ marginTop: '.6rem' }}>That page does not exist. <Link to="/">Go home</Link> or <Link to="/sos">open SOS</Link>.</p></Page>
}

const s = (el: React.ReactNode) => <Suspense fallback={<Page><Loading lines={5} /></Page>}>{el}</Suspense>

const router = createBrowserRouter([
  { path: '/', element: <Home /> },
  { path: '/d/:pin', element: s(<Destination />) },
  { path: '/p/:qid', element: s(<Destination />) },
  { path: '/explore', element: s(<Explore />) },
  { path: '/plan', element: s(<Plan />) },
  { path: '/trips', element: s(<Trips />) },
  { path: '/trips/:id', element: s(<Trip />) },
  { path: '/trips/:id/kit', element: s(<Kit />) },
  { path: '/t/:token', element: s(<Shared />) },
  { path: '/sos', element: s(<Sos />) },
  { path: '/alerts', element: s(<Alerts />) },
  { path: '/signin', element: s(<SignIn />) },
  { path: '/account', element: s(<Account />) },
  { path: '/about', element: s(<About />) },
  { path: '/admin', element: s(<Admin />) },
  { path: '*', element: <NotFound /> },
])

registerSW({ immediate: true })
startCheckinSync()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppProvider>
      <RouterProvider router={router} />
    </AppProvider>
  </StrictMode>,
)
