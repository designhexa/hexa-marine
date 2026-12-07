import { Component, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Canvas, useFrame, useThree, type ThreeEvent } from '@react-three/fiber'
import { Environment, Html, Lightformer, OrbitControls, OrthographicCamera, PerspectiveCamera, Sky, Stars, useGLTF, useProgress } from '@react-three/drei'
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib'
import * as THREE from 'three'
import { Box, Cuboid, Grid3x3, Layers, Maximize, Minimize, Moon, PanelLeftClose, PanelLeftOpen, RefreshCcw, RotateCw, Square, Sun, Tag, X } from 'lucide-react'
import { dprRange, hasWebGL, prefersReducedMotion } from '../core/performance'

/**
 * VesselViewer — reusable GLB viewer.
 * glTF frame: X = bow(+), Y = up, Z = starboard(+). Model origin = keel baseline, so the
 * model is lowered by `draft` to put the waterline at y = 0.
 */
export type ViewId = 'iso' | 'port' | 'starboard' | 'bow' | 'stern' | 'top' | 'bottom'

/** Deck layers of the GLB (DECK_xx empties). Index 0 = lowest. */
export const DECKS = [
  { id: 'DECK_00_TANK_TOP', tag: 'D00', name: 'Tank Top · Machinery', z: 1.4, cx: -4, dist: 88 },
  { id: 'DECK_01_MAIN', tag: 'D01', name: 'Main Deck', z: 6.5, cx: 13, dist: 46 },
  { id: 'DECK_02_ACCOMMODATION', tag: 'D02', name: 'Accommodation Deck', z: 9.5, cx: 12.5, dist: 42 },
  { id: 'DECK_03_BRIDGE', tag: 'D03', name: 'Bridge Deck', z: 12.5, cx: 13, dist: 40 },
] as const
/** vertical distance between exploded layers, metres */
const GAP = 8

export interface PickInfo {
  kind: 'room' | 'equipment'
  id: string
  name: string
  deck: number
  category?: string
  detail?: string
  size?: [number, number, number]
}

export interface VesselViewerProps {
  modelUrl: string
  previewUrl?: string
  draft?: number
  loa?: number
  className?: string
  onLoaded?: (root: THREE.Object3D) => void
}

interface Pose { pos: THREE.Vector3; target: THREE.Vector3 }
const TARGET = new THREE.Vector3(0, 2, 0)

function viewPose(view: ViewId, loa: number, ex = 0): Pose {
  const d = loa * (1.05 + 0.1 * ex)
  const p: Record<ViewId, [number, number, number]> = {
    iso: [d * 0.72, d * 0.42, d * 0.9],
    port: [0, d * 0.12, -d],
    starboard: [0, d * 0.12, d],
    bow: [d, d * 0.14, 0],
    stern: [-d, d * 0.14, 0],
    top: [0.001, d * 1.1, 0.001],
    bottom: [0.001, -d * 0.9, 0.001],
  }
  const t = TARGET.clone().setY(2 + 12 * ex)
  const pos = new THREE.Vector3(...p[view])
  pos.y += 12 * ex
  return { pos, target: t }
}

function deckPose(deck: number, ex: number, draft: number): Pose {
  const d = DECKS[deck]
  const ty = d.z + 1 + ex * deck * GAP - draft
  const target = new THREE.Vector3(d.cx, ty, 0)
  return { target, pos: new THREE.Vector3(d.cx + d.dist * 0.22, ty + d.dist * 0.78, d.dist * 0.5) }
}

const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)

/** CameraController — smooth transitions between poses. */
function CameraController({ goal, nonce, ortho }: { goal: Pose; nonce: number; ortho: boolean }) {
  const camera = useThree((s) => s.camera)
  const controls = useThree((s) => s.controls) as OrbitControlsImpl | null
  const pose = useRef<Pose>({ pos: goal.pos.clone(), target: goal.target.clone() })
  const anim = useRef<{ t: number; from: Pose; to: Pose } | null>(null)

  useEffect(() => {
    anim.current = { t: 0, from: { pos: pose.current.pos.clone(), target: pose.current.target.clone() }, to: { pos: goal.pos.clone(), target: goal.target.clone() } }
  }, [nonce, goal])

  // snap to the last pose when the camera object is swapped (perspective <-> orthographic)
  useEffect(() => {
    camera.position.copy(pose.current.pos)
    controls?.target.copy(pose.current.target)
    controls?.update()
  }, [camera, controls, ortho])

  useFrame((_, dt) => {
    if (anim.current && controls) {
      const a = anim.current
      a.t = Math.min(1, a.t + dt / (prefersReducedMotion() ? 0.01 : 1.1))
      const k = ease(a.t)
      camera.position.lerpVectors(a.from.pos, a.to.pos, k)
      controls.target.lerpVectors(a.from.target, a.to.target, k)
      if (a.t >= 1) anim.current = null
    }
    controls?.update()
    pose.current.pos.copy(camera.position)
    if (controls) pose.current.target.copy(controls.target)
  })
  return null
}

function Sea({ night }: { night: boolean }) {
  return (
    <mesh rotation-x={-Math.PI / 2} position-y={0}>
      <planeGeometry args={[2400, 2400]} />
      <meshStandardMaterial color={night ? '#06141f' : '#16587a'} roughness={0.25} metalness={0.2} transparent opacity={0.5} depthWrite={false} side={THREE.DoubleSide} />
    </mesh>
  )
}

const SHELL_PARTS = new Set(['superstructure', 'bulwark', 'roof', 'windows', 'doors'])
type Layer = 'hull' | 'shell' | 'room' | 'furn' | 'solid'
interface Prepared { mesh: THREE.Mesh; owner: THREE.Object3D; layer: Layer; deck: number; op: number }
interface RoomLabel { id: string; name: string; deck: number; pos: THREE.Vector3 }

function deckIndexOf(o: THREE.Object3D): number {
  for (let p: THREE.Object3D | null = o; p; p = p.parent) {
    const i = DECKS.findIndex((d) => d.id === p!.name)
    if (i >= 0) return i
  }
  return -1
}

/** GLTFLoader puts node extras on the Group when a mesh has several materials, so look up to the owning node. */
function ownerOf(o: THREE.Object3D): THREE.Object3D {
  for (let p: THREE.Object3D | null = o; p; p = p.parent) {
    const u = p.userData
    if (u.part || u.room_id || u.equipment_id) return p
  }
  return o
}

function toPick(o: THREE.Object3D): PickInfo | null {
  const u = o.userData
  const deck = deckIndexOf(o)
  const box = new THREE.Box3().setFromObject(o)
  const sz = box.getSize(new THREE.Vector3())
  if (u.room_id) return { kind: 'room', id: u.room_id, name: u.room_name, deck, category: u.category, detail: u.function, size: [sz.x, sz.z, 0] }
  if (u.equipment_id) return { kind: 'equipment', id: u.equipment_id, name: u.equipment_name, deck, category: u.kind, size: [sz.x, sz.z, sz.y] }
  return null
}

interface ModelProps {
  url: string
  draft: number
  wireframe: boolean
  explode: number
  focus: number
  labels: boolean
  highlight: string | null
  onLoaded?: (r: THREE.Object3D) => void
  onRooms: (rooms: PickInfo[]) => void
  onPick: (p: PickInfo | null) => void
  onHover: (id: string | null) => void
}

function VesselModel({ url, draft, wireframe, explode, focus, labels, highlight, onLoaded, onRooms, onPick, onHover }: ModelProps) {
  const gltf = useGLTF(url)
  const { scene, items, decks, roomLabels, rooms } = useMemo(() => {
    const sc = gltf.scene.clone(true)
    sc.updateMatrixWorld(true)
    const list: Prepared[] = []
    const roomLabels: RoomLabel[] = []
    const rooms: PickInfo[] = []
    sc.traverse((o) => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      m.material = Array.isArray(m.material) ? m.material.map((x) => x.clone()) : m.material.clone()
      const owner = ownerOf(m)
      const part = owner.userData.part as string | undefined
      const layer: Layer = owner.name.startsWith('HULL') || m.name.startsWith('HULL') ? 'hull' : part === 'room' ? 'room' : part === 'furniture' ? 'furn' : part && SHELL_PARTS.has(part) ? 'shell' : 'solid'
      list.push({ mesh: m, owner, layer, deck: deckIndexOf(m), op: 1 })
      if (part === 'room') {
        const box = new THREE.Box3().setFromObject(owner)
        const c = box.getCenter(new THREE.Vector3())
        const deck = deckIndexOf(owner)
        if (!roomLabels.some((r) => r.id === owner.userData.room_id)) {
          roomLabels.push({ id: owner.userData.room_id, name: owner.userData.room_name, deck, pos: new THREE.Vector3(c.x, box.min.y + 0.6, c.z) })
          const info = toPick(owner)
          if (info) rooms.push(info)
        }
      }
    })
    const decks = DECKS.map((d) => sc.getObjectByName(d.id) ?? null)
    return { scene: sc, items: list, decks, roomLabels, rooms }
  }, [gltf.scene])

  const labelGroups = useRef<(THREE.Group | null)[]>([])
  const st = useRef({ ex: 0, fx: 0, dv: [1, 1, 1, 1], dirty: true })

  useEffect(() => {
    for (const it of items) for (const mat of Array.isArray(it.mesh.material) ? it.mesh.material : [it.mesh.material]) {
      ;(mat as THREE.MeshStandardMaterial).wireframe = wireframe
      mat.side = THREE.DoubleSide
    }
  }, [items, wireframe])
  useEffect(() => { onLoaded?.(scene) }, [scene, onLoaded])
  useEffect(() => { onRooms(rooms) }, [rooms, onRooms])
  useEffect(() => () => useGLTF.clear(url), [url])
  useEffect(() => () => {
    for (const it of items) for (const mat of Array.isArray(it.mesh.material) ? it.mesh.material : [it.mesh.material]) mat.dispose()
  }, [items])

  // highlight picked / hovered room or equipment
  useEffect(() => {
    for (const it of items) {
      const u = it.owner.userData
      const on = !!highlight && (u.room_id === highlight || u.equipment_id === highlight)
      if (!u.room_id && !u.equipment_id) continue
      for (const mat of Array.isArray(it.mesh.material) ? it.mesh.material : [it.mesh.material]) {
        const m = mat as THREE.MeshStandardMaterial
        if (!m.emissive) continue
        m.emissive.set(on ? '#22d3ee' : '#000000')
        m.emissiveIntensity = on ? 0.55 : 0
      }
    }
  }, [items, highlight])

  useFrame((_, dt) => {
    const s = st.current
    const k = prefersReducedMotion() ? 1 : 1 - Math.exp(-dt * 5)
    const fxT = focus >= 0 ? 1 : 0
    let moving = false
    const step = (cur: number, to: number) => {
      const n = Math.abs(to - cur) < 0.002 ? to : cur + (to - cur) * k
      if (n !== cur) moving = true
      return n
    }
    s.ex = step(s.ex, explode)
    s.fx = step(s.fx, fxT)
    for (let i = 0; i < 4; i++) {
      const to = focus < 0 ? 1 : i === focus ? 1 : i > focus ? 0 : 0.12
      s.dv[i] = step(s.dv[i], to)
      const y = s.ex * i * GAP
      const d = decks[i]
      if (d && d.position.y !== y) d.position.y = y
      const g = labelGroups.current[i]
      if (g) g.position.y = y
    }
    if (!moving && !s.dirty) return
    s.dirty = false
    const xr = Math.max(s.ex, s.fx)
    const hullOp = 1 - 0.72 * xr
    const shellOp = 1 - 0.86 * xr
    for (const it of items) {
      const dv = it.deck >= 0 ? s.dv[it.deck] : 1
      const f = it.layer === 'hull' ? hullOp * (focus >= 0 ? 0.55 : 1) : it.layer === 'shell' ? shellOp : 1
      const op = dv * f
      it.op = op
      it.mesh.visible = op > 0.02
      for (const mat of Array.isArray(it.mesh.material) ? it.mesh.material : [it.mesh.material]) {
        const solid = op > 0.995
        if (mat.opacity !== op) mat.opacity = op
        if (mat.transparent === solid) { mat.transparent = !solid; mat.needsUpdate = true }
        mat.depthWrite = solid
      }
    }
  })
  useEffect(() => { st.current.dirty = true }, [focus, explode])

  const pickAt = (e: ThreeEvent<PointerEvent | MouseEvent>): PickInfo | null => {
    for (const hit of e.intersections) {
      const o = hit.object
      if (!o.visible) continue
      const it = items.find((x) => x.mesh === o)
      if (!it) continue
      if (it.layer === 'furn') continue
      const info = toPick(it.owner)
      if (info && (it.deck < 0 || st.current.dv[it.deck] > 0.3)) return info
      if (it.op > 0.5) return null // opaque surface in front blocks picking behind it
    }
    return null
  }

  const shownDecks = (i: number) => labels && (focus >= 0 ? i === focus : explode > 0.5)
  return (
    <group position={[0, -draft, 0]}>
      <primitive
        object={scene}
        onPointerMove={(e: ThreeEvent<PointerEvent>) => { e.stopPropagation(); onHover(pickAt(e)?.id ?? null) }}
        onPointerOut={() => onHover(null)}
        onClick={(e: ThreeEvent<MouseEvent>) => { e.stopPropagation(); onPick(pickAt(e)) }}
      />
      {DECKS.map((d, i) => (
        <group key={d.id} ref={(el) => { labelGroups.current[i] = el }}>
          {shownDecks(i) && roomLabels.filter((r) => r.deck === i).map((r) => (
            <Html key={r.id} position={r.pos} center zIndexRange={[10, 0]} style={{ pointerEvents: 'none' }}>
              <span className="spec whitespace-nowrap rounded-sm bg-ocean/80 px-1.5 py-0.5 text-[10px] text-white">{r.name}</span>
            </Html>
          ))}
          {labels && explode > 0.5 && focus < 0 && (
            <Html position={[d.cx, d.z + 0.2, -11]} center zIndexRange={[10, 0]} style={{ pointerEvents: 'none' }}>
              <span className="spec whitespace-nowrap rounded-sm bg-cyan px-2 py-0.5 text-[10px] font-bold text-ocean">{d.tag} · {d.name.toUpperCase()}</span>
            </Html>
          )}
        </group>
      ))}
    </group>
  )
}

function Lighting({ night }: { night: boolean }) {
  return (
    <>
      <hemisphereLight args={[night ? '#16304a' : '#cfe4f5', night ? '#02070c' : '#1a3a52', night ? 0.35 : 0.9]} />
      <directionalLight position={[60, 80, 40]} intensity={night ? 0.5 : 2.2} color={night ? '#9db8d6' : '#fff4e0'} />
      <directionalLight position={[-20, -60, 10]} intensity={night ? 0.3 : 1.4} color="#9fd4ea" />
      <Environment resolution={64} environmentIntensity={night ? 0.25 : 0.9}>
        <Lightformer form="rect" intensity={night ? 0.6 : 3} position={[0, 10, -10]} scale={[40, 10, 1]} />
        <Lightformer form="rect" intensity={night ? 0.3 : 1.5} position={[20, 4, 15]} scale={[30, 6, 1]} />
      </Environment>
      {night ? <Stars radius={600} depth={80} count={1800} factor={5} fade /> : <Sky distance={3000} sunPosition={[200, 60, 120]} turbidity={6} rayleigh={1.2} />}
      <fog attach="fog" args={[night ? '#050f18' : '#8fb4cc', 200, night ? 900 : 1500]} />
    </>
  )
}

function LoadingOverlay({ previewUrl }: { previewUrl?: string }) {
  const { progress } = useProgress()
  return (
    <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-ocean/80">
      {previewUrl && <img src={previewUrl} alt="" className="absolute inset-0 h-full w-full object-cover opacity-30 blur-sm" />}
      <div className="relative w-56">
        <p className="spec mb-2 text-center text-cyan">LOADING MODEL {Math.round(progress)}%</p>
        <div className="h-px w-full bg-white/20"><div className="h-px bg-cyan transition-all" style={{ width: `${progress}%` }} /></div>
      </div>
    </div>
  )
}

function Fallback({ previewUrl, message }: { previewUrl?: string; message: string }) {
  return (
    <div className="absolute inset-0 flex items-center justify-center bg-ocean" role="img" aria-label="HEXA Voyager preview image">
      {previewUrl && <img src={previewUrl} alt="HEXA Voyager preview" className="absolute inset-0 h-full w-full object-cover" />}
      <p className="glass spec relative px-4 py-2 text-steel">{message}</p>
    </div>
  )
}

class ErrorBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch(e: unknown) { console.error('VesselViewer error', e) }
  render() { return this.state.failed ? this.props.fallback : this.props.children }
}

const VIEWS: { id: ViewId; label: string }[] = [
  { id: 'port', label: 'PORT' }, { id: 'starboard', label: 'STBD' }, { id: 'bow', label: 'BOW' }, { id: 'stern', label: 'STERN' }, { id: 'top', label: 'TOP' }, { id: 'bottom', label: 'BTM' },
]

export function VesselViewer({ modelUrl, previewUrl, draft = 5, loa = 65, className = '', onLoaded }: VesselViewerProps) {
  const box = useRef<HTMLDivElement>(null)
  const [webgl] = useState(hasWebGL)
  const [ready, setReady] = useState(false)
  const [night, setNight] = useState(false)
  const [ortho, setOrtho] = useState(false)
  const [wire, setWire] = useState(false)
  const [auto, setAuto] = useState(!prefersReducedMotion())
  const [fs, setFs] = useState(false)
  const [view, setView] = useState<ViewId>('iso')
  const [nonce, setNonce] = useState(0)
  const [explode, setExplode] = useState(0)
  const [focus, setFocus] = useState(-1)
  const [labels, setLabels] = useState(true)
  const [panel, setPanel] = useState(() => typeof window === 'undefined' || window.innerWidth >= 1100)
  const [rooms, setRooms] = useState<PickInfo[]>([])
  const [picked, setPicked] = useState<PickInfo | null>(null)
  const [hover, setHover] = useState<string | null>(null)
  const exFlag = explode > 0.5 ? 1 : 0
  const goal = useMemo(() => (focus >= 0 ? deckPose(focus, explode, draft) : viewPose(view, loa, exFlag)), [view, loa, exFlag, focus, explode, draft])
  const dpr = useMemo(dprRange, [])

  useEffect(() => {
    const h = () => setFs(document.fullscreenElement === box.current)
    document.addEventListener('fullscreenchange', h)
    return () => document.removeEventListener('fullscreenchange', h)
  }, [])

  const go = (v: ViewId) => { setFocus(-1); setView(v); setNonce((n) => n + 1); setAuto(false) }
  const reset = () => { setFocus(-1); setView('iso'); setNonce((n) => n + 1) }
  const pickDeck = (i: number) => { setFocus(i); setPicked(null); setAuto(false); setNonce((n) => n + 1) }
  const toggleExplode = () => { setExplode((e) => (e > 0.5 ? 0 : 1)); setAuto(false) }
  const onLoadedRef = useRef(onLoaded)
  useEffect(() => { onLoadedRef.current = onLoaded })
  const handleLoaded = useCallback((r: THREE.Object3D) => { setReady(true); onLoadedRef.current?.(r) }, [])
  const handleRooms = useCallback((r: PickInfo[]) => setRooms(r), [])
  const handlePick = useCallback((p: PickInfo | null) => setPicked(p), [])
  const handleHover = useCallback((id: string | null) => setHover((h) => (h === id ? h : id)), [])

  const btn = (active: boolean) =>
    `flex h-9 min-w-9 items-center justify-center px-2 spec transition-colors ${active ? 'bg-cyan text-ocean' : 'text-steel hover:bg-white/10'}`
  const row = (active: boolean) =>
    `flex w-full items-center gap-2 px-2 py-1.5 text-left spec transition-colors ${active ? 'bg-cyan text-ocean' : 'text-steel hover:bg-white/10'}`

  if (!webgl) return <div className={`relative overflow-hidden ${className}`}><Fallback previewUrl={previewUrl} message="WebGL unavailable — showing preview image" /></div>

  const deckRooms = focus >= 0 ? rooms.filter((r) => r.deck === focus) : []

  return (
    <div ref={box} className={`relative overflow-hidden bg-ocean ${className}`} style={{ cursor: hover ? 'pointer' : undefined }}>
      <ErrorBoundary fallback={<Fallback previewUrl={previewUrl} message="3D model could not be loaded — showing preview image" />}>
        <Canvas dpr={dpr} gl={{ antialias: true, powerPreference: 'high-performance' }} style={{ background: night ? '#050f18' : '#b4cde0' }} onPointerMissed={() => setPicked(null)}>
          {ortho
            ? <OrthographicCamera makeDefault zoom={13} near={-500} far={2000} position={[50, 30, 60]} />
            : <PerspectiveCamera makeDefault fov={38} near={0.5} far={9000} position={[50, 30, 60]} />}
          <OrbitControls makeDefault enableDamping dampingFactor={0.08} autoRotate={auto} autoRotateSpeed={0.5} minDistance={8} maxDistance={400} maxPolarAngle={Math.PI} />
          <CameraController goal={goal} nonce={nonce} ortho={ortho} />
          <Lighting night={night} />
          <Sea night={night} />
          <Suspense fallback={null}>
            <VesselModel url={modelUrl} draft={draft} wireframe={wire} explode={explode} focus={focus} labels={labels} highlight={hover ?? picked?.id ?? null}
              onLoaded={handleLoaded} onRooms={handleRooms} onPick={handlePick} onHover={handleHover} />
          </Suspense>
        </Canvas>
        {!ready && <LoadingOverlay previewUrl={previewUrl} />}
      </ErrorBoundary>

      {ready && (
        <div className="absolute left-3 top-10 z-20 flex max-h-[calc(100%-7rem)] flex-col items-start gap-2">
          <button className="glass flex h-8 w-8 items-center justify-center text-steel hover:text-cyan" onClick={() => setPanel((p) => !p)} aria-label={panel ? 'Hide deck panel' : 'Show deck panel'} aria-expanded={panel}>
            {panel ? <PanelLeftClose size={15} /> : <PanelLeftOpen size={15} />}
          </button>
          {panel && (
            <div className="glass flex w-60 max-w-[70vw] flex-col gap-3 overflow-y-auto p-3" aria-label="Deck explorer">
              <div>
                <p className="spec mb-1 flex items-center gap-1.5 text-cyan"><Layers size={13} /> DECKS</p>
                <button className={row(focus < 0)} onClick={() => { setFocus(-1); setNonce((n) => n + 1) }} aria-pressed={focus < 0}>ALL DECKS</button>
                {[...DECKS].reverse().map((d) => {
                  const i = DECKS.indexOf(d)
                  return <button key={d.id} className={row(focus === i)} onClick={() => pickDeck(i)} aria-pressed={focus === i}><b>{d.tag}</b><span className="truncate">{d.name}</span></button>
                })}
              </div>
              <div>
                <label className="spec flex items-center justify-between text-cyan" htmlFor="ex-range">EXPLODE <span>{Math.round(explode * 100)}%</span></label>
                <input id="ex-range" type="range" min={0} max={1} step={0.01} value={explode} onChange={(e) => setExplode(parseFloat(e.target.value))} className="mt-1 w-full accent-cyan" />
                <div className="mt-1 flex gap-1">
                  <button className={`${btn(explode > 0.5)} flex-1`} onClick={toggleExplode}>{explode > 0.5 ? 'ASSEMBLE' : 'EXPLODE'}</button>
                  <button className={btn(labels)} onClick={() => setLabels((l) => !l)} aria-pressed={labels} aria-label="Room labels" title="Room labels"><Tag size={14} /></button>
                </div>
              </div>
              {deckRooms.length > 0 && (
                <div>
                  <p className="spec mb-1 text-cyan">ROOMS · {DECKS[focus].tag} ({deckRooms.length})</p>
                  <div className="max-h-48 overflow-y-auto">
                    {deckRooms.map((r) => <button key={r.id} className={row(picked?.id === r.id)} onClick={() => setPicked(r)} onMouseEnter={() => setHover(r.id)} onMouseLeave={() => setHover(null)}><span className="truncate">{r.name}</span></button>)}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {picked && (
        <div className="glass absolute right-3 top-10 z-20 w-64 max-w-[60vw] p-3" role="dialog" aria-label={`${picked.name} details`}>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="spec text-cyan">{picked.kind === 'room' ? 'ROOM' : 'EQUIPMENT'} · {picked.id}</p>
              <h3 className="mt-1 text-base font-bold leading-tight">{picked.name}</h3>
            </div>
            <button onClick={() => setPicked(null)} aria-label="Close details" className="text-steel hover:text-cyan"><X size={15} /></button>
          </div>
          <dl className="spec mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-steel">
            {picked.deck >= 0 && <><dt className="text-steel/60">DECK</dt><dd>{DECKS[picked.deck].tag} · {DECKS[picked.deck].name}</dd></>}
            {picked.category && <><dt className="text-steel/60">{picked.kind === 'room' ? 'TYPE' : 'KIND'}</dt><dd>{picked.category}</dd></>}
            {picked.detail && <><dt className="text-steel/60">FUNCTION</dt><dd>{picked.detail}</dd></>}
            {picked.size && <><dt className="text-steel/60">SIZE</dt><dd>{picked.size.filter((n) => n > 0).map((n) => n.toFixed(1)).join(' × ')} m</dd></>}
            {picked.size && picked.kind === 'room' && <><dt className="text-steel/60">AREA</dt><dd>{(picked.size[0] * picked.size[1]).toFixed(1)} m²</dd></>}
          </dl>
          <p className="spec mt-2 text-[9px] text-steel/50">DEMONSTRATION DATA · NOT AN ENGINEERING DOCUMENT</p>
        </div>
      )}

      <div className="glass absolute bottom-4 left-1/2 z-20 flex max-w-[96%] -translate-x-1/2 items-center gap-px overflow-x-auto" role="toolbar" aria-label="Viewer controls">
        <button className={btn(false)} onClick={reset} title="Reset camera" aria-label="Reset camera"><RefreshCcw size={15} /></button>
        <button className={btn(auto)} onClick={() => setAuto((a) => !a)} title="Auto rotate" aria-label="Auto rotate" aria-pressed={auto}><RotateCw size={15} /></button>
        <button className={btn(explode > 0.5)} onClick={toggleExplode} title="Exploded deck view" aria-label="Exploded view" aria-pressed={explode > 0.5}><Layers size={15} /></button>
        <span className="mx-1 h-5 w-px bg-white/20" />
        {VIEWS.map((v) => <button key={v.id} className={btn(view === v.id && focus < 0)} onClick={() => go(v.id)} aria-pressed={view === v.id && focus < 0}>{v.label}</button>)}
        <span className="mx-1 h-5 w-px bg-white/20" />
        <button className={btn(!ortho)} onClick={() => setOrtho(false)} title="Perspective" aria-label="Perspective view"><Cuboid size={15} /></button>
        <button className={btn(ortho)} onClick={() => setOrtho(true)} title="Orthographic" aria-label="Orthographic view"><Square size={15} /></button>
        <span className="mx-1 h-5 w-px bg-white/20" />
        <button className={btn(!night)} onClick={() => setNight(false)} title="Day mode" aria-label="Day mode"><Sun size={15} /></button>
        <button className={btn(night)} onClick={() => setNight(true)} title="Night mode" aria-label="Night mode"><Moon size={15} /></button>
        <button className={btn(wire)} onClick={() => setWire((w) => !w)} title="Technical wireframe" aria-label="Wireframe" aria-pressed={wire}><Grid3x3 size={15} /></button>
        <button className={btn(false)} onClick={() => (fs ? document.exitFullscreen() : box.current?.requestFullscreen())} title="Fullscreen" aria-label="Fullscreen">{fs ? <Minimize size={15} /> : <Maximize size={15} />}</button>
      </div>
      <p className="spec pointer-events-none absolute left-4 top-3 z-20 flex items-center gap-2 text-ocean/80"><Box size={13} /> HEXA VOYAGER · DEMO MODEL</p>
    </div>
  )
}
export default VesselViewer
