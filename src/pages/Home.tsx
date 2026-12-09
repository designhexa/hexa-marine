import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, Hand, Mail, MapPin, Phone } from 'lucide-react'
import company from '../data/company.json'
import vessels from '../data/vessels.json'
import { hasWebGL } from '../engine/core/performance'

const HeroVessel = lazy(() => import('../engine/vessel/HeroVessel'))

const SPECS: [string, string][] = [['LOA', '20.83 m'], ['BREADTH', '4.80 m'], ['DRAUGHT', '1.07 m'], ['TYPE', 'Fast Crew Boat']]
const MODES = ['SOLID', 'WIREFRAME', 'INTERIOR']

/** a column that sits beside the boat on wide screens and below it on phones */
const col = 'pointer-events-none relative z-10 flex min-h-[100svh] flex-col justify-end px-6 pb-14 pt-[52svh] md:justify-center md:px-16 md:py-24 md:pt-24'

export default function Home() {
  const [ready, setReady] = useState(false)
  const [mode, setMode] = useState(0)
  const gl = hasWebGL()
  const progress = useRef(0)
  const secs = useRef<(HTMLElement | null)[]>([])
  const express = vessels.vessels.find((v) => v.id === 'express-2')

  // scroll position expressed in sections: 0 hero, 1 profile, 2 contact (centres of the sections are the key frames)
  useEffect(() => {
    const onScroll = () => {
      // wide screens: key frame when a section is centred; phones: when its top reaches the viewport top (its copy starts below the boat)
      const wide = innerWidth >= innerHeight
      const vc = wide ? innerHeight / 2 : 0
      const c = secs.current.map((e) => { const r = e!.getBoundingClientRect(); return wide ? r.top + r.height / 2 : r.top })
      let p = 0
      if (vc >= c[c.length - 1]) p = c.length - 1
      else if (vc > c[0]) { const i = c.findIndex((v, j) => vc >= v && vc < c[j + 1]); p = i + (vc - c[i]) / (c[i + 1] - c[i]) }
      // the last section can never reach the viewport centre, so ease to the final state over the last stretch of the page
      const left = document.documentElement.scrollHeight - innerHeight - scrollY
      p += (c.length - 1 - p) * Math.min(1, Math.max(0, 1 - left / 220))
      progress.current = p
      setMode(Math.round(p))
    }
    onScroll()
    addEventListener('scroll', onScroll, { passive: true })
    addEventListener('resize', onScroll)
    return () => { removeEventListener('scroll', onScroll); removeEventListener('resize', onScroll) }
  }, [])
  const ref = (i: number) => (e: HTMLElement | null) => { secs.current[i] = e }

  return (
    <main className="relative">
      <div className="fixed inset-0 z-0 bg-[radial-gradient(ellipse_at_70%_40%,#1d5273_0%,#12354d_38%,#081b2b_80%)]">
        {gl ? (
          <Suspense fallback={null}><HeroVessel progress={progress} onReady={() => setReady(true)} /></Suspense>
        ) : (
          <img src={express?.preview} alt="Express 2 fast crew boat" className="absolute inset-0 h-full w-full object-cover opacity-60" />
        )}
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-ocean/70 via-transparent to-ocean/30" />
      </div>

      {/* state indicator */}
      <div className={`glass pointer-events-none fixed right-5 top-20 z-20 flex items-center gap-3 px-3 py-2 transition-opacity duration-700 md:right-10 ${ready ? 'opacity-100' : 'opacity-0'}`}>
        <Hand size={14} className="text-cyan" />
        <span className="spec text-steel">DRAG TO TURN</span>
        <span className="spec text-steel/40">|</span>
        <span className="spec text-cyan">{MODES[mode]}</span>
      </div>

      <section ref={ref(0)} className={col}>
        <p className="spec mb-4 text-cyan">EXPRESS 2 · FAST CREW BOAT</p>
        <h1 className="max-w-xl text-4xl font-extrabold leading-[1.15] md:text-6xl">Navigating Excellence.<br />Engineering Reliability.</h1>
        <p className="mt-5 max-w-md text-base text-steel/85 md:text-lg">{company.subheadline}</p>
        <div className="pointer-events-auto mt-8 flex flex-wrap gap-3">
          <Link to="/vessel-viewer/express-2" className="bg-cyan px-6 py-3 font-semibold text-ocean hover:bg-white">Explore Express 2 in 3D</Link>
          <Link to="/fleet" className="glass px-6 py-3 hover:border-cyan">View Fleet</Link>
        </div>
        <dl className="mt-8 flex flex-wrap gap-x-8 gap-y-2">
          {SPECS.map(([k, v]) => (<div key={k}><dt className="spec text-steel/60">{k}</dt><dd className="font-heading text-lg font-bold">{v}</dd></div>))}
        </dl>
        <ChevronDown className="mt-8 animate-bounce text-steel/70" aria-hidden />
      </section>

      <section ref={ref(1)} className={`${col} md:items-end`}>
        <div className="md:w-[40%]">
          <p className="spec mb-4 text-cyan">COMPANY PROFILE</p>
          <h2 className="text-3xl font-extrabold leading-tight md:text-5xl">{company.legalName}</h2>
          <p className="mt-4 text-steel/85">Established {company.established} · {company.headquarters}. {company.subheadline}</p>
          <div className="mt-8 grid grid-cols-2 gap-6">
            {company.stats.map((s) => (
              <div key={s.label}><p className="font-heading text-3xl font-extrabold text-cyan md:text-4xl">{s.value.toLocaleString('en-US')}{'suffix' in s ? s.suffix : ''}</p><p className="spec mt-1 text-steel/70">{s.label.toUpperCase()}</p></div>
            ))}
          </div>
          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            {company.divisions.map((d) => (
              <article key={d.id} className="glass p-4">
                <h3 className="font-bold">{d.name}</h3>
                <ul className="mt-2 space-y-0.5 text-sm text-steel/75">{d.services.map((x) => <li key={x}>{x}</li>)}</ul>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section ref={ref(2)} className={col}>
        <p className="spec mb-4 text-cyan">CONTACT</p>
        <h2 className="max-w-md text-3xl font-extrabold leading-tight md:text-5xl">Look inside. Then talk to us.</h2>
        <p className="mt-4 max-w-md text-steel/85">Every deck and room of Express 2 is modelled. Tell us about your crew transfer or charter need.</p>
        <ul className="pointer-events-auto mt-8 space-y-3 text-steel">
          <li className="flex items-center gap-3"><Mail size={18} className="text-cyan" />{company.contact.email}</li>
          <li className="flex items-center gap-3"><Phone size={18} className="text-cyan" />{company.contact.phone}</li>
          <li className="flex items-center gap-3"><MapPin size={18} className="text-cyan" />{company.contact.address}</li>
        </ul>
        <div className="pointer-events-auto mt-8 flex flex-wrap gap-3">
          <Link to="/vessel-viewer/express-2" className="bg-cyan px-6 py-3 font-semibold text-ocean hover:bg-white">Open deck-by-deck viewer</Link>
          <Link to="/vessel-viewer/express-2?view=ga" className="glass px-6 py-3 hover:border-cyan">General Arrangement</Link>
        </div>
        <p className="spec mt-10 text-steel/50">{company.disclaimer}</p>
      </section>
    </main>
  )
}
