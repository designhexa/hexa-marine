import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import Nav from './components/Nav'
import Home from './pages/Home'

const VesselViewerPage = lazy(() => import('./pages/VesselViewerPage'))
const GAPage = lazy(() => import('./pages/GAPage'))
const FleetPage = lazy(() => import('./pages/FleetPage'))

export default function App() {
  return (
    <>
      <Nav />
      <Suspense fallback={<div className="spec p-24 text-cyan">LOADING…</div>}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/fleet" element={<FleetPage />} />
          <Route path="/vessel-viewer/:id?" element={<VesselViewerPage />} />
          <Route path="/general-arrangement/:id?" element={<GAPage />} />
        </Routes>
      </Suspense>
    </>
  )
}
