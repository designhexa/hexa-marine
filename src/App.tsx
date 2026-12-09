import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useParams } from 'react-router-dom'
import Nav from './components/Nav'
import Home from './pages/Home'

const VesselViewerPage = lazy(() => import('./pages/VesselViewerPage'))
/** the GA now lives inside the viewer: keep old /general-arrangement links working */
function GARedirect() { const { id } = useParams(); return <Navigate to={`/vessel-viewer/${id ?? ''}?view=ga`.replace('//', '/')} replace /> }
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
          <Route path="/general-arrangement/:id?" element={<GARedirect />} />
        </Routes>
      </Suspense>
    </>
  )
}
