import { lazy, Suspense, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, Hand } from 'lucide-react'
import company from '../data/company.json'
import vessels from '../data/vessels.json'
import { hasWebGL } from '../engine/core/performance'

const HeroVessel = lazy(() => import('../engine/vessel/HeroVessel'))

const SPECS: [string, string][] = [['LOA', '20.83 m'], ['BREADTH', '4.80 m'], ['DRAUGHT', '1.07 m'], ['TYPE', 'Fast Crew Boat']]

export default function Home() {
  const [ready, setReady] = useState(false)
  const gl = hasWebGL()
  const express = vessels.vessels.find((v) => v.id === 'express-2')
  return (
    <main>
      <section className="relative h-[100svh] min-h-[560px] overflow-hidden bg-[#b4cde0]">
        {gl ? (
          <Suspense fallback={null}><HeroVessel onReady={() => setReady(true)} /></Suspense>
        ) : (
          <img src={express?.preview} alt="Express 2 fast crew boat" className="absolute inset-0 h-full w-full object-cover" />
        )}
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-ocean via-ocean/30 to-transparent" />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-ocean/75 via-ocean/10 to-transparent" />

        <div className="pointer-events-none absolute inset-x-0 bottom-0 px-6 pb-14 md:px-16">
          <p className="spec mb-4 text-cyan">EXPRESS 2 · FAST CREW BOAT</p>
          <h1 className="max-w-4xl text-4xl font-extrabold leading-[0.95] md:text-7xl">Navigating Excellence.<br />Engineering Reliability.</h1>
          <p className="mt-5 max-w-lg text-base text-steel/85 md:text-lg">{company.subheadline}</p>
          <div className="pointer-events-auto mt-8 flex flex-wrap gap-3">
            <Link to="/vessel-viewer/express-2" className="bg-cyan px-6 py-3 font-semibold text-ocean hover:bg-white">Explore Express 2 in 3D</Link>
            <Link to="/fleet" className="glass px-6 py-3 hover:border-cyan">View Fleet</Link>
          </div>
          <dl className="mt-8 flex flex-wrap gap-x-8 gap-y-2">
            {SPECS.map(([k, v]) => (
              <div key={k}><dt className="spec text-steel/60">{k}</dt><dd className="font-heading text-lg font-bold">{v}</dd></div>
            ))}
          </dl>
        </div>

        <div className={`glass pointer-events-none absolute right-5 top-24 flex items-center gap-2 px-3 py-2 transition-opacity duration-700 md:right-10 ${ready ? 'opacity-100' : 'opacity-0'}`}>
          <Hand size={14} className="text-cyan" /><span className="spec text-steel">DRAG OR SWIPE TO TURN THE BOAT</span>
        </div>
        <ChevronDown className="pointer-events-none absolute bottom-4 right-6 animate-bounce text-steel/70 md:right-16" aria-hidden />
      </section>

      <section className="bg-gradient-to-b from-ocean to-marine px-6 py-20 md:px-16">
        <div className="grid grid-cols-2 gap-8 md:grid-cols-4">
          {company.stats.map((s) => (
            <div key={s.label}><p className="font-heading text-4xl font-extrabold text-cyan md:text-5xl">{s.value.toLocaleString('en-US')}{'suffix' in s ? s.suffix : ''}</p><p className="spec mt-2 text-steel/70">{s.label.toUpperCase()}</p></div>
          ))}
        </div>
        <div className="mt-16 grid gap-6 md:grid-cols-2">
          {company.divisions.map((d) => (
            <article key={d.id} className="border border-white/15 p-6">
              <h2 className="text-2xl font-bold">{d.name}</h2>
              <ul className="mt-4 space-y-1 text-steel/80">{d.services.map((s) => <li key={s}>{s}</li>)}</ul>
            </article>
          ))}
        </div>
        <p className="spec mt-12 text-steel/50">{company.disclaimer}</p>
      </section>
    </main>
  )
}
