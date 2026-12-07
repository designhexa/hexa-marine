import { useParams } from 'react-router-dom'
import VesselTabs from '../components/VesselTabs'
import { findVessel } from '../data/fleet'

export default function GAPage() {
  const v = findVessel(useParams().id)
  return (
    <main className="px-4 pb-10 pt-20 md:px-10">
      <h1 className="text-3xl font-extrabold md:text-5xl">{v.name} — General Arrangement</h1>
      <p className="spec mt-2 text-steel/60">{v.source ? 'SUPPLIED REFERENCE DRAWING' : 'DUMMY GA · NOT AN ENGINEERING DOCUMENT'}</p>
      <VesselTabs base="/general-arrangement" active={v.id} />
      <img src={v.ga} alt={`${v.name} general arrangement drawing`} className="mt-6 w-full max-w-[1800px] border border-white/10 bg-white" />
    </main>
  )
}
