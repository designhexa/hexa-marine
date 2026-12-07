import { useCallback, useState } from 'react'
import type * as THREE from 'three'
import VesselViewer from '../engine/vessel/VesselViewer'
import { useJson } from '../engine/core/AssetLoader'
import type { VesselMetadata } from '../types/vessel'

interface Check { label: string; ok: boolean; detail: string }

export default function VesselViewerPage() {
  const { data: meta } = useJson<VesselMetadata>('/models/vessels/hexa-voyager-metadata.json')
  const [checks, setChecks] = useState<Check[] | null>(null)

  const onLoaded = useCallback((root: THREE.Object3D) => {
    const names = new Set<string>()
    root.traverse((o) => names.add(o.name))
    const hier = ['VESSEL_ROOT', 'HULL', 'DECK_00_TANK_TOP', 'DECK_01_MAIN', 'DECK_02_ACCOMMODATION', 'DECK_03_BRIDGE', 'EQUIPMENT', 'PROPULSION', 'HOTSPOTS', 'CAMERA_TARGETS']
    const missingH = hier.filter((n) => !names.has(n))
    const rooms = [...names].filter((n) => n.startsWith('RM_'))
    setChecks([
      { label: 'Object hierarchy', ok: missingH.length === 0, detail: missingH.length ? 'missing: ' + missingH.join(', ') : `${hier.length}/${hier.length} nodes present` },
      { label: 'Room objects (RM_*)', ok: rooms.length > 0, detail: `${rooms.length} found` },
    ])
  }, [])

  const roomsInMeta = meta?.rooms.length ?? 0
  return (
    <main className="px-4 pb-10 pt-20 md:px-10">
      <h1 className="text-3xl font-extrabold md:text-5xl">HEXA Voyager — Viewer</h1>
      <p className="spec mt-2 text-steel/60">PHASE 1 BLOCKOUT MODEL · DEMONSTRATION DATA</p>
      <VesselViewer className="mt-6 h-[68vh] min-h-[420px] w-full" modelUrl="/models/vessels/hexa-voyager.glb" previewUrl="/models/vessels/hexa-voyager-preview.webp" draft={5} loa={65} onLoaded={onLoaded} />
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
