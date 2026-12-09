import { forwardRef, lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Box, ChevronDown, Hand, Mail, MapPin, MoveHorizontal, MoveVertical, Phone, PlayCircle, Ship, Waves } from 'lucide-react'
import company from '../data/company.json'
import vessels from '../data/vessels.json'
import { hasWebGL } from '../engine/core/performance'

const HeroVessel = lazy(() => import('../engine/vessel/HeroVessel'))

const SPECS = [['LOA', '20.83 m', MoveHorizontal], ['BREADTH', '4.80 m', MoveVertical], ['DRAUGHT', '1.07 m', Waves], ['TYPE', 'Fast Crew Boat', Ship]] as const
const MODES = ['SOLID', 'WIREFRAME', 'INTERIOR']

/** a column that sits beside the boat on wide screens and below it on phones */
/** dusk sky, hills and glowing waves behind the hero; fades out as the page scrolls */
const Scenery = forwardRef<HTMLDivElement>(function Scenery(_, ref) {
  return (
    <div ref={ref} className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden>
      <div className="absolute inset-0" style={{ background: 'linear-gradient(180deg,#0a2a58 0%,#0d447f 24%,#1763a3 40%,#0b4379 41%,#08305c 62%,#051f40 100%)' }} />
      <div className="absolute inset-0" style={{ background: 'radial-gradient(ellipse 34% 20% at 88% 40%, rgba(255,176,110,.7), rgba(255,120,130,.28) 55%, transparent 75%)' }} />
      <div className="absolute inset-0" style={{ background: 'radial-gradient(ellipse 12% 24% at 88% 50%, rgba(255,170,110,.28), transparent 70%)' }} />
      <div className="absolute right-[3%] top-[17%] h-[7%] w-[34%] rounded-full bg-gradient-to-r from-transparent via-[#ffb48a]/55 to-[#ff8f9c]/30 blur-2xl" />
      <div className="absolute right-[24%] top-[27%] h-[4%] w-[16%] rounded-full bg-gradient-to-r from-transparent via-[#ffc9a0]/45 to-transparent blur-xl" />
      <div className="absolute left-[35%] top-[22%] h-[4%] w-[12%] rounded-full bg-gradient-to-r from-transparent via-[#ffd7bd]/40 to-transparent blur-xl" />
      <svg className="absolute inset-x-0" style={{ top: '24%', height: '17.2%' }} viewBox="0 0 1604 160" preserveAspectRatio="none">
        <defs><linearGradient id="hill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1b4f86" /><stop offset="1" stopColor="#0f3563" /></linearGradient></defs>
        <path fill="url(#hill)" d="M0 160V152H500C590 118 700 92 790 98C860 103 925 128 1000 142C1060 120 1150 92 1230 88C1310 84 1390 100 1450 122C1510 144 1560 156 1604 160V160Z" />
      </svg>
      <svg className="absolute inset-x-0 bottom-0 h-[26%] w-full" viewBox="0 0 1600 220" preserveAspectRatio="none">
        <defs><linearGradient id="wv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3fd4ff" stopOpacity=".28" /><stop offset="1" stopColor="#0a4d86" stopOpacity="0" /></linearGradient></defs>
        <path fill="url(#wv)" d="M0 150C250 70 520 205 820 150C1120 95 1350 25 1600 60V220H0Z" />
        <path fill="none" stroke="#5fe0ff" strokeWidth="2.5" style={{ filter: 'drop-shadow(0 0 6px #3fd4ff)' }} d="M0 150C250 70 520 205 820 150C1120 95 1350 25 1600 60" />
        <path fill="none" stroke="#3fd4ff" strokeOpacity=".5" strokeWidth="1.5" d="M0 178C300 110 560 215 860 175C1140 138 1380 70 1600 100" />
        <path fill="none" stroke="#3fd4ff" strokeOpacity=".25" strokeWidth="1" d="M0 200C320 150 600 220 900 195C1180 170 1400 120 1600 140" />
      </svg>
    </div>
  )
})

const col = 'pointer-events-none relative z-10 flex min-h-[100svh] flex-col justify-end px-6 pb-14 pt-[52svh] md:min-h-[86svh] md:justify-center md:px-16 md:py-20 md:pt-24'

export default function Home() {
  const [ready, setReady] = useState(false)
  const [mode, setMode] = useState(0)
  const gl = hasWebGL()
  const progress = useRef(0)
  const secs = useRef<(HTMLElement | null)[]>([])
  const scenery = useRef<HTMLDivElement>(null)
  const { hash } = useLocation()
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
      if (scenery.current) scenery.current.style.opacity = String(Math.min(1, Math.max(0, 1 - p * 1.5)))   // dusk scenery belongs to the hero only
      setMode(Math.round(p))
    }
    onScroll()
    addEventListener('scroll', onScroll, { passive: true })
    addEventListener('resize', onScroll)
    return () => { removeEventListener('scroll', onScroll); removeEventListener('resize', onScroll) }
  }, [])
  // nav anchors (/#about, /#services, /#contact)
  useEffect(() => {
    if (!hash) return
    const t = setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 60)
    return () => clearTimeout(t)
  }, [hash])
  const ref = (i: number) => (e: HTMLElement | null) => { secs.current[i] = e }

  return (
    <main className="relative">
      <div className="fixed inset-0 z-0 bg-[radial-gradient(ellipse_at_70%_40%,#1d5273_0%,#12354d_38%,#081b2b_80%)]">
        <Scenery ref={scenery} />
        {gl ? (
          <Suspense fallback={null}><HeroVessel progress={progress} onReady={() => setReady(true)} /></Suspense>
        ) : (
          <img src={express?.preview} alt="Express 2 fast crew boat" className="absolute inset-0 h-full w-full object-cover opacity-60" />
        )}
      </div>

      {/* state indicator */}
      <div className={`glass pointer-events-none fixed right-5 top-20 z-20 flex items-center gap-3 px-3 py-2 transition-opacity duration-700 md:right-10 ${ready ? 'opacity-100' : 'opacity-0'}`}>
        <Hand size={14} className="text-cyan" />
        <span className="spec text-steel">DRAG TO TURN</span>
        <span className="spec text-steel/40">|</span>
        <span className="spec text-cyan">{MODES[mode]}</span>
      </div>

      <section ref={ref(0)} className={col}>
        <div className="md:w-[40%]">
          <p className="spec mb-5 flex items-center gap-3 tracking-[0.18em] text-steel"><span className="h-0.5 w-10 bg-cyan" />EXPRESS 2 <span className="text-steel/50">·</span> FAST CREW BOAT</p>
          <h1 className="text-5xl font-extrabold leading-[1.08] md:text-5xl lg:text-6xl">Navigating<br />Excellence.<br />Engineering<br /><span className="text-cyan">Reliability.</span></h1>
          <p className="mt-5 max-w-md text-base text-steel/85 md:text-base">{company.subheadline}</p>
          <div className="pointer-events-auto mt-6 flex flex-wrap gap-3">
            <Link to="/vessel-viewer/express-2" className="flex items-center gap-2 rounded-full bg-gradient-to-r from-cyan to-[#35e0d0] px-6 py-3 font-semibold text-ocean shadow-[0_0_24px_rgba(57,185,215,0.55)] hover:brightness-110"><Box size={18} />Explore Vessel</Link>
            <Link to="/fleet" className="glass flex items-center gap-2 rounded-full border-cyan/60 px-6 py-3 hover:border-cyan"><PlayCircle size={18} className="text-cyan" />View Fleet</Link>
          </div>
          <dl className="mt-8 flex flex-wrap gap-y-4">
            {SPECS.map(([k, v, Icon], i) => (
              <div key={k} className={`pr-5 ${i ? 'border-l border-white/20 pl-5' : ''}`}><Icon size={20} className="mb-1.5 text-cyan" aria-hidden /><dt className="spec text-steel/60">{k}</dt><dd className="font-heading text-base font-bold md:text-lg">{v}</dd></div>
            ))}
          </dl>
        </div>
        <p className="spec absolute bottom-10 left-[40%] right-0 hidden items-center justify-center gap-3 text-steel/80 md:flex"><MoveHorizontal size={16} className="text-cyan" />Drag to Rotate</p>
        <ChevronDown className="mt-8 animate-bounce text-steel/70 md:hidden" aria-hidden />
      </section>

      <section ref={ref(1)} id="about" className={`${col} md:items-end`}>
        <div className="md:w-[40%]">
          <p className="spec mb-4 text-cyan">COMPANY PROFILE</p>
          <h2 className="text-3xl font-extrabold leading-tight md:text-5xl">{company.legalName}</h2>
          <p className="mt-4 text-steel/85">Established {company.established} · {company.headquarters}. {company.subheadline}</p>
          <div className="mt-8 grid grid-cols-2 gap-6">
            {company.stats.map((s) => (
              <div key={s.label}><p className="font-heading text-3xl font-extrabold text-cyan md:text-4xl">{s.value.toLocaleString('en-US')}{'suffix' in s ? s.suffix : ''}</p><p className="spec mt-1 text-steel/70">{s.label.toUpperCase()}</p></div>
            ))}
          </div>
          <div id="services" className="mt-8 grid scroll-mt-24 gap-4 sm:grid-cols-2">
            {company.divisions.map((d) => (
              <article key={d.id} className="glass p-4">
                <h3 className="font-bold">{d.name}</h3>
                <ul className="mt-2 space-y-0.5 text-sm text-steel/75">{d.services.map((x) => <li key={x}>{x}</li>)}</ul>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section ref={ref(2)} id="contact" className={col}>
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
