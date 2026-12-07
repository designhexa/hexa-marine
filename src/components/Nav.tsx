import { Link, NavLink } from 'react-router-dom'

const links = [{ to: '/', label: 'Home' }, { to: '/fleet', label: 'Fleet' }, { to: '/vessel-viewer', label: 'Vessel Viewer' }, { to: '/general-arrangement', label: 'General Arrangement' }]

export default function Nav() {
  return (
    <header className="glass fixed inset-x-0 top-0 z-50 flex items-center justify-between px-5 py-3 md:px-10">
      <Link to="/" className="font-heading text-lg font-extrabold tracking-tight">HEXA<span className="text-cyan"> MARINE</span></Link>
      <nav className="flex gap-5 text-sm text-steel">
        {links.map((l) => (
          <NavLink key={l.to} to={l.to} end={l.to === '/'} className={({ isActive }) => (isActive ? 'text-cyan' : 'hover:text-white')}>{l.label}</NavLink>
        ))}
      </nav>
    </header>
  )
}
