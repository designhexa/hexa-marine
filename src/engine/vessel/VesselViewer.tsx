import { Component, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Environment, Lightformer, OrbitControls, OrthographicCamera, PerspectiveCamera, Sky, Stars, useGLTF, useProgress } from '@react-three/drei'
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib'
import * as THREE from 'three'
import { Box, Cuboid, Grid3x3, Maximize, Minimize, Moon, RefreshCcw, RotateCw, Square, Sun } from 'lucide-react'
import { dprRange, hasWebGL, prefersReducedMotion } from '../core/performance'

/**
 * VesselViewer — reusable GLB viewer.
 * glTF frame: X = bow(+), Y = up, Z = starboard(+). Model origin = keel baseline, so the
 * model is lowered by `draft` to put the waterline at y = 0.
 */
export type ViewId = 'iso' | 'port' | 'starboard' | 'bow' | 'stern' | 'top' | 'bottom'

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

function viewPose(view: ViewId, loa: number): Pose {
  const d = loa * 1.15
  const p: Record<ViewId, [number, number, number]> = {
    iso: [d * 0.72, d * 0.42, d * 0.9],
    port: [0, d * 0.12, -d],
    starboard: [0, d * 0.12, d],
    bow: [d, d * 0.14, 0],
    stern: [-d, d * 0.14, 0],
    top: [0.001, d * 1.1, 0.001],
    bottom: [0.001, -d * 0.9, 0.001],
  }
  return { pos: new THREE.Vector3(...p[view]), target: TARGET.clone() }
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

function VesselModel({ url, draft, wireframe, onLoaded }: { url: string; draft: number; wireframe: boolean; onLoaded?: (r: THREE.Object3D) => void }) {
  const gltf = useGLTF(url)
  const scene = useMemo(() => gltf.scene.clone(true), [gltf.scene])
  useEffect(() => {
    scene.traverse((o) => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
        ;(mat as THREE.MeshStandardMaterial).wireframe = wireframe
        mat.side = THREE.DoubleSide
      }
    })
  }, [scene, wireframe])
  useEffect(() => {
    onLoaded?.(scene)
  }, [scene, onLoaded])
  useEffect(() => () => useGLTF.clear(url), [url])
  return <primitive object={scene} position={[0, -draft, 0]} />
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
  const goal = useMemo(() => viewPose(view, loa), [view, loa])
  const dpr = useMemo(dprRange, [])

  useEffect(() => {
    const h = () => setFs(document.fullscreenElement === box.current)
    document.addEventListener('fullscreenchange', h)
    return () => document.removeEventListener('fullscreenchange', h)
  }, [])

  const go = (v: ViewId) => { setView(v); setNonce((n) => n + 1); setAuto(false) }
  const reset = () => { setView('iso'); setNonce((n) => n + 1) }
  const onLoadedRef = useRef(onLoaded)
  useEffect(() => { onLoadedRef.current = onLoaded })
  const handleLoaded = useCallback((r: THREE.Object3D) => { setReady(true); onLoadedRef.current?.(r) }, [])

  const btn = (active: boolean) =>
    `flex h-9 min-w-9 items-center justify-center px-2 spec transition-colors ${active ? 'bg-cyan text-ocean' : 'text-steel hover:bg-white/10'}`

  if (!webgl) return <div className={`relative overflow-hidden ${className}`}><Fallback previewUrl={previewUrl} message="WebGL unavailable — showing preview image" /></div>

  return (
    <div ref={box} className={`relative overflow-hidden bg-ocean ${className}`}>
      <ErrorBoundary fallback={<Fallback previewUrl={previewUrl} message="3D model could not be loaded — showing preview image" />}>
        <Canvas dpr={dpr} gl={{ antialias: true, powerPreference: 'high-performance' }} style={{ background: night ? '#050f18' : '#b4cde0' }}>
          {ortho
            ? <OrthographicCamera makeDefault zoom={13} near={-500} far={2000} position={[50, 30, 60]} />
            : <PerspectiveCamera makeDefault fov={38} near={0.5} far={9000} position={[50, 30, 60]} />}
          <OrbitControls makeDefault enableDamping dampingFactor={0.08} autoRotate={auto} autoRotateSpeed={0.5} minDistance={12} maxDistance={400} maxPolarAngle={Math.PI} />
          <CameraController goal={goal} nonce={nonce} ortho={ortho} />
          <Lighting night={night} />
          <Sea night={night} />
          <Suspense fallback={null}>
            <VesselModel url={modelUrl} draft={draft} wireframe={wire} onLoaded={handleLoaded} />
          </Suspense>
        </Canvas>
        {!ready && <LoadingOverlay previewUrl={previewUrl} />}
      </ErrorBoundary>

      <div className="glass absolute bottom-4 left-1/2 z-20 flex -translate-x-1/2 items-center gap-px overflow-x-auto" role="toolbar" aria-label="Viewer controls">
        <button className={btn(false)} onClick={reset} title="Reset camera" aria-label="Reset camera"><RefreshCcw size={15} /></button>
        <button className={btn(auto)} onClick={() => setAuto((a) => !a)} title="Auto rotate" aria-label="Auto rotate" aria-pressed={auto}><RotateCw size={15} /></button>
        <span className="mx-1 h-5 w-px bg-white/20" />
        {VIEWS.map((v) => <button key={v.id} className={btn(view === v.id)} onClick={() => go(v.id)} aria-pressed={view === v.id}>{v.label}</button>)}
        <span className="mx-1 h-5 w-px bg-white/20" />
        <button className={btn(!ortho)} onClick={() => setOrtho(false)} title="Perspective" aria-label="Perspective view"><Cuboid size={15} /></button>
        <button className={btn(ortho)} onClick={() => setOrtho(true)} title="Orthographic" aria-label="Orthographic view"><Square size={15} /></button>
        <span className="mx-1 h-5 w-px bg-white/20" />
        <button className={btn(!night)} onClick={() => setNight(false)} title="Day mode" aria-label="Day mode"><Sun size={15} /></button>
        <button className={btn(night)} onClick={() => setNight(true)} title="Night mode" aria-label="Night mode"><Moon size={15} /></button>
        <button className={btn(wire)} onClick={() => setWire((w) => !w)} title="Technical wireframe" aria-label="Wireframe" aria-pressed={wire}><Grid3x3 size={15} /></button>
        <button className={btn(false)} onClick={() => (fs ? document.exitFullscreen() : box.current?.requestFullscreen())} title="Fullscreen" aria-label="Fullscreen">{fs ? <Minimize size={15} /> : <Maximize size={15} />}</button>
      </div>
      <p className="spec pointer-events-none absolute left-4 top-4 z-20 flex items-center gap-2 text-ocean/80"><Box size={13} /> HEXA VOYAGER · DEMO MODEL</p>
    </div>
  )
}
export default VesselViewer
