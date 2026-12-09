import { NavLink } from 'react-router-dom'
import { modelled } from '../data/fleet'

export default function VesselTabs({ base, active, search = '' }: { base: string; active: string; search?: string }) {
  return (
    <nav className="mt-4 flex flex-wrap gap-2" aria-label="Choose vessel">
      {modelled.map((v) => (
        <NavLink key={v.id} to={`${base}/${v.id}${search}`} className={`spec border px-3 py-1.5 ${v.id === active ? 'border-cyan bg-cyan text-ocean' : 'border-white/25 text-steel hover:border-cyan'}`}>
          {v.name.toUpperCase()}
        </NavLink>
      ))}
    </nav>
  )
}
