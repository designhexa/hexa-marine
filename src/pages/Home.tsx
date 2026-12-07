import { Link } from 'react-router-dom'
import company from '../data/company.json'

export default function Home() {
  return (
    <main className="flex min-h-screen flex-col justify-center bg-gradient-to-b from-ocean to-marine px-6 pt-20 md:px-16">
      <p className="spec mb-6 text-cyan">PHASE 1 · VESSEL PROOF OF CONCEPT — HOMEPAGE NOT BUILT YET</p>
      <h1 className="max-w-5xl text-5xl font-extrabold leading-[0.95] md:text-8xl">Navigating Excellence.<br />Engineering Reliability.</h1>
      <p className="mt-6 max-w-xl text-lg text-steel/80">{company.subheadline}</p>
      <div className="mt-10 flex flex-wrap gap-4">
        <Link to="/vessel-viewer" className="bg-cyan px-6 py-3 font-semibold text-ocean hover:bg-white">Open HEXA Voyager Viewer</Link>
        <Link to="/general-arrangement" className="border border-white/30 px-6 py-3 hover:border-cyan">View General Arrangement</Link>
      </div>
      <p className="spec mt-16 text-steel/50">{company.disclaimer}</p>
    </main>
  )
}
