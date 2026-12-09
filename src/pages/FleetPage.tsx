import { Link } from 'react-router-dom'
import { fleet, fleetDisclaimer } from '../data/fleet'

export default function FleetPage() {
  return (
    <main className="px-4 pb-10 pt-20 md:px-10">
      <h1 className="text-3xl font-extrabold md:text-5xl">Fleet</h1>
      <p className="spec mt-2 text-steel/60">{fleetDisclaimer}</p>
      <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {fleet.map((v) => (
          <li key={v.id} className="glass flex flex-col">
            {v.preview
              ? <img src={v.preview} alt={`${v.name} 3D render`} className="aspect-video w-full object-cover" />
              : <div className="spec flex aspect-video w-full items-center justify-center bg-white/5 text-steel/40">MODEL NOT AVAILABLE YET</div>}
            <div className="flex flex-1 flex-col p-4">
              <p className="spec text-cyan">{v.type.toUpperCase()}</p>
              <h2 className="mt-1 text-xl font-bold">{v.name}</h2>
              <p className="spec mt-2 text-steel/70">LOA {v.loa} m · B {v.breadth} m · T {v.draft} m{v.yearBuilt ? ` · ${v.yearBuilt}` : ''}{v.callSign ? ` · CALL SIGN ${v.callSign}` : ''}</p>
              {v.source && <p className="mt-2 text-xs text-steel/50">{v.source}</p>}
              {v.model && (
                <div className="mt-auto flex gap-3 pt-4 text-sm">
                  <Link to={`/vessel-viewer/${v.id}`} className="bg-cyan px-4 py-2 font-semibold text-ocean hover:bg-white">Open 3D</Link>
                  <Link to={`/vessel-viewer/${v.id}?view=ga`} className="border border-white/30 px-4 py-2 hover:border-cyan">GA drawing</Link>
                </div>
              )}
            </div>
          </li>
        ))}
      </ul>
    </main>
  )
}
