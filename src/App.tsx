import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import Nav from './components/Nav'
import Home from './pages/Home'

const VesselViewerPage = lazy(() => import('./pages/VesselViewerPage'))
const GAPage = lazy(() => import('./pages/GAPage'))

export default function App() {
  return (
    <>
      <Nav />
      <Suspense fallback={<div className="spec p-24 text-cyan">LOADING…</div>}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/vessel-viewer" element={<VesselViewerPage />} />
          <Route path="/general-arrangement" element={<GAPage />} />
        </Routes>
      </Suspense>
    </>
  )
}
