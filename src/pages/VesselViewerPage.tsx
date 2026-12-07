import { useCallback, useState } from 'react'
import { useParams } from 'react-router-dom'
import VesselTabs from '../components/VesselTabs'
import { findVessel, type FleetVessel } from '../data/fleet'
import type * as THREE from 'three'
import VesselViewer from '../engine/vessel/VesselViewer'
import { useJson } from '../engine/core/AssetLoader'
import type { VesselMetadata } from '../types/vessel'

interface Check { label: string; ok: boolean; detail: string }

export default function VesselViewerPage() {
  const vessel = findVessel(useParams().id)
  // keyed by vessel so viewer state (camera, deck, explode) never leaks from one hull to the next
  return <Viewer key={vessel.id} vessel={vessel} />
}

function Viewer({ vessel }: { vessel: FleetVessel }) {
  const { data: meta } = useJson<VesselMetadata>(vessel.metadata!)
  const [checks, setChecks] = useState<Check[] | null>(null)

  const onLoaded = useCallback((root: THREE.Object3D) => {
    const names = new Set<string>()
    root.traverse((o) => names.add(o.name))
    const hier = ['VESSEL_ROOT', 'HULL', ...vessel.decks!.map((d) => d.id), 'HOTSPOTS', 'CAMERA_TARGETS']
    const missingH = hier.filter((n) => !names.has(n))
    const rooms = new Set<string>()
    root.traverse((o) => { if (o.userData.room_id) rooms.add(o.userData.room_id) })
    setChecks([
      { label: 'Object hierarchy', ok: missingH.length === 0, detail: missingH.length ? 'missing: ' + missingH.join(', ') : `${hier.length}/${hier.length} nodes present` },
      { label: 'Room objects (RM_*)', ok: rooms.size > 0, detail: `${rooms.size} found` },
    ])
  }, [vessel])

  const roomsInMeta = meta?.rooms.length ?? 0
  return (
    <main className="px-4 pb-10 pt-20 md:px-10">
      <h1 className="text-3xl font-extrabold md:text-5xl">{vessel.name} — Viewer</h1>
      <p className="spec mt-2 text-steel/60">{vessel.type.toUpperCase()} · {vessel.source ? 'MODELLED FROM SUPPLIED DRAWING AND PHOTOS' : 'DEMONSTRATION DATA'}</p>
      <VesselTabs base="/vessel-viewer" active={vessel.id} />
      <VesselViewer className="mt-6 h-[68vh] min-h-[420px] w-full" modelUrl={vessel.model!} previewUrl={vessel.preview} decks={vessel.decks!} explodeGap={vessel.explodeGap} label={vessel.name.toUpperCase()} waterline={vessel.waterline ?? vessel.draft} loa={vessel.loa} breadth={vessel.breadth} onLoaded={onLoaded} />
      <section className="mt-6 grid gap-4 md:grid-cols-3">
        <div className="glass p-4"><h2 className="spec text-cyan">LOADED MODEL CHECK</h2>
          {checks ? checks.map((c) => <p key={c.label} className="spec mt-2">{c.ok ? '✔' : '✖'} {c.label}: {c.detail}</p>) : <p className="spec mt-2 text-steel/60">waiting for model…</p>}
          <p className="spec mt-2">{roomsInMeta ? `Metadata rooms: ${roomsInMeta}` : ''}</p></div>
        <div className="glass p-4 md:col-span-2"><h2 className="spec text-cyan">PRINCIPAL DIMENSIONS</h2>
          <p className="spec mt-2">LOA {meta?.dimensions.loa} m · B {meta?.dimensions.breadth} m · D {meta?.dimensions.depth} m · T {meta?.dimensions.draft} m</p>
          <p className="mt-3 text-sm text-steel/60">{meta?.meta.disclaimer}</p></div>
      </section>
    </main>
  )
}
