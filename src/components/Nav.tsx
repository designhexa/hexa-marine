import { useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { ChevronDown, Menu, Search, Waves, X } from 'lucide-react'
import company from '../data/company.json'

const link = 'relative py-2 text-sm text-steel transition-colors hover:text-white'
const active = 'text-cyan after:absolute after:inset-x-0 after:-bottom-0.5 after:h-0.5 after:rounded-full after:bg-cyan'

export default function Nav() {
  const [open, setOpen] = useState(false)
  const [sub, setSub] = useState(false)
  const loc = useLocation()
  const close = () => { setOpen(false); setSub(false) }
  // in-page anchors only highlight on the Home page
  const anchor = (id: string, label: string) => (
    <Link to={{ pathname: '/', hash: id }} onClick={close} className={`${link} ${loc.pathname === '/' && loc.hash === `#${id}` ? active : ''}`}>{label}</Link>
  )
  const nav = (to: string, label: string, end = false) => (
    <NavLink to={to} end={end} onClick={close} className={({ isActive }) => `${link} ${isActive && !(to === '/' && loc.hash) ? active : ''}`}>{label}</NavLink>
  )
  return (
    <header className="fixed inset-x-0 top-0 z-50 px-3 pt-3 md:px-8">
      <div className="glass mx-auto flex max-w-[1500px] items-center justify-between gap-4 rounded-2xl px-4 py-2.5 shadow-[0_0_30px_rgba(57,185,215,0.15)] md:px-7">
        <Link to="/" onClick={close} className="flex items-center gap-2 font-heading text-lg font-extrabold tracking-tight">
          <Waves className="text-cyan" size={30} strokeWidth={2.2} aria-hidden />HEXA<span className="-ml-1.5 text-cyan"> MARINE</span>
        </Link>

        <nav className={`${open ? 'flex' : 'hidden'} absolute inset-x-3 top-full mt-2 flex-col gap-1 rounded-2xl border border-white/15 bg-ocean/95 p-4 lg:static lg:mt-0 lg:flex lg:flex-row lg:items-center lg:gap-8 lg:border-0 lg:bg-transparent lg:p-0`} aria-label="Main">
          {nav('/', 'Home', true)}
          {nav('/fleet', 'Fleet')}
          {nav('/vessel-viewer', 'Vessel Viewer')}
          <div className="relative" onMouseEnter={() => setSub(true)} onMouseLeave={() => setSub(false)}>
            <button className={`${link} flex items-center gap-1`} aria-expanded={sub} aria-haspopup="menu" onClick={() => setSub((v) => !v)}>Services <ChevronDown size={14} /></button>
            {sub && (
              <div className="left-0 top-full z-10 min-w-48 rounded-xl border border-white/15 bg-ocean/95 p-2 lg:absolute" role="menu">
                {company.divisions.map((d) => (
                  <Link key={d.id} role="menuitem" to={{ pathname: '/', hash: 'services' }} onClick={close} className="block rounded-lg px-3 py-2 text-sm text-steel hover:bg-white/10 hover:text-white">{d.name}</Link>
                ))}
              </div>
            )}
          </div>
          {anchor('about', 'About Us')}
          {anchor('contact', 'Contact')}
        </nav>

        <div className="flex items-center gap-3">
          {/* language and search are visual placeholders for now: the site is English-only and has no searchable content yet */}
          <span className="spec hidden items-center gap-1.5 rounded-full border border-white/25 px-3 py-1.5 text-steel sm:flex" title="English only for now">EN <ChevronDown size={13} /></span>
          <Search size={19} className="hidden text-steel sm:block" aria-hidden />
          <button className="text-steel lg:hidden" aria-label={open ? 'Close menu' : 'Open menu'} aria-expanded={open} onClick={() => setOpen((v) => !v)}>{open ? <X size={24} /> : <Menu size={24} />}</button>
        </div>
      </div>
    </header>
  )
}
