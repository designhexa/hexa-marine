import { Suspense, useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Environment, Lightformer, useGLTF } from '@react-three/drei'
import * as THREE from 'three'
import { dprRange, prefersReducedMotion } from '../core/performance'
import { rippleNormals } from './VesselViewer'

/**
 * HeroVessel — Express 2 as a scroll-driven landing-page stage (no sea, the boat is the focus).
 * `progress` is the scroll position in sections: 0 = solid boat, 1 = wireframe, 2 = interior (hull and
 * shell turn glass, decks lift apart). Values in between cross-fade. Drag / swipe turns the boat.
 */
const MODEL = '/models/vessels/express-2.glb'
const WATERLINE = 1.68   // sea height above the model baseline; the base disc sits at world y = 0
const SHELL_PARTS = new Set(['superstructure', 'bulwark', 'roof', 'windows', 'doors'])
type Layer = 'hull' | 'shell' | 'room' | 'furn' | 'solid'
interface Item { mesh: THREE.Mesh; layer: Layer; mats: THREE.Material[] }
interface Drive { yaw: number; vel: number; pitch: number; hoverX: number; hoverY: number; down: boolean; idle: number; roll: number }

const clamp01 = (v: number) => Math.min(1, Math.max(0, v))
const smooth = (v: number) => { const t = clamp01(v); return t * t * (3 - 2 * t) }
/** piecewise-linear value along the sections */
const along = (p: number, v: number[]) => { const i = Math.min(v.length - 2, Math.max(0, Math.floor(p))); return v[i] + (v[i + 1] - v[i]) * clamp01(p - i) }

function Boat({ drive, progress }: { drive: React.MutableRefObject<Drive>; progress: React.MutableRefObject<number> }) {
  const gltf = useGLTF(MODEL)
  const reduced = useMemo(prefersReducedMotion, [])
  const { scene, items, wire, wireMat, decks } = useMemo(() => {
    const sc = gltf.scene.clone(true)
    const list: Item[] = []
    sc.traverse((o) => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      m.material = Array.isArray(m.material) ? m.material.map((x) => x.clone()) : m.material.clone()
      const mats = Array.isArray(m.material) ? m.material : [m.material]
      let part: string | undefined, fade: string | undefined, onHull = false
      for (let p: THREE.Object3D | null = m; p; p = p.parent) {
        part = part ?? p.userData?.part
        fade = fade ?? p.userData?.fade
        if (p.name.startsWith('HULL')) onHull = true
      }
      const layer: Layer = onHull ? 'hull' : part === 'room' ? 'room' : part === 'furniture' ? 'furn' : fade === 'shell' || (part && SHELL_PARTS.has(part)) ? 'shell' : 'solid'
      for (const mt of mats) { mt.transparent = true; mt.side = THREE.DoubleSide }
      list.push({ mesh: m, layer, mats })
    })
    // wireframe twin of the exterior
    const wm = new THREE.MeshBasicMaterial({ color: '#46c8e6', wireframe: true, transparent: true, opacity: 0, depthWrite: false })
    const tw = gltf.scene.clone(true)
    tw.traverse((o) => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      m.material = wm
      for (let p: THREE.Object3D | null = m; p; p = p.parent) if (p.userData?.part === 'room' || p.userData?.part === 'furniture') m.visible = false
    })
    const decks = ['DECK_00_LOWER', 'DECK_01_MAIN', 'DECK_02_WHEELHOUSE'].map((n) => {
      const d = sc.getObjectByName(n) ?? null
      return d ? { d, y: d.position.y } : null
    })
    return { scene: sc, items: list, wire: tw, wireMat: wm, decks }
  }, [gltf.scene])
  useEffect(() => () => { useGLTF.clear(MODEL); wireMat.dispose() }, [wireMat])
  useEffect(() => () => { for (const it of items) for (const m of it.mats) m.dispose() }, [items])

  const pivot = useRef<THREE.Group>(null)
  const rock = useRef<THREE.Group>(null)
  const camera = useThree((s) => s.camera) as THREE.PerspectiveCamera
  const size = useThree((s) => s.size)
  const look = useMemo(() => new THREE.Vector3(0, 1.3, 0), [])
  const [pos, right, up, shift, aim, cur] = useMemo(() => [0, 1, 2, 3, 4, 5].map(() => new THREE.Vector3(30, 8, 20)), [])

  useFrame(({ clock }, dt) => {
    const d = drive.current
    const p = progress.current
    const t = clock.elapsedTime
    if (!d.down) {
      d.yaw += d.vel * dt
      d.vel *= Math.pow(0.04, dt)
      d.idle += dt
      if (!reduced && p >= 0.5 && d.idle > 2.5) d.vel += (0.14 - d.vel) * Math.min(1, dt * 0.6)
      // hero: rest on the port side, so after a drag the boat eases back to it
      if (p < 0.5 && d.idle > 3 && Math.abs(d.vel) < 0.3) d.yaw += (Math.round(d.yaw / (2 * Math.PI)) * 2 * Math.PI - d.yaw) * Math.min(1, dt * 1.2)
    }
    d.roll += ((-d.vel * 0.05) - d.roll) * Math.min(1, dt * 4)
    if (pivot.current) pivot.current.rotation.y = d.yaw
    if (rock.current) {
      const a = reduced ? 0 : 1
      rock.current.rotation.z = d.roll + Math.sin(t * 0.9) * 0.01 * a
      rock.current.position.y = -WATERLINE + Math.sin(t * 1.1) * 0.04 * a
    }

    // --- states: a0 solid, a1 wireframe, a2 interior (hat functions along the scroll) ---
    const a0 = clamp01(1 - p), a1 = p <= 1 ? clamp01(p) : clamp01(2 - p), a2 = clamp01(p - 1)
    const w = smooth(a1), k = smooth(a2), base = smooth(a0)
    wireMat.opacity = w * 0.85
    wire.visible = w > 0.01
    for (const it of items) {
      const o = clamp01(it.layer === 'hull' ? base + k * 0.12 : it.layer === 'shell' ? base + k * 0.1 : it.layer === 'solid' ? base + k : k)
      it.mesh.visible = o > 0.01
      for (const m of it.mats) { m.opacity = o; m.depthWrite = o > 0.98 }
    }
    decks.forEach((e, i) => { if (e) e.d.position.y = e.y + k * i * 1.5 })

    // --- camera ---
    const aspect = size.width / size.height
    const side = aspect >= 1
    const dist = THREE.MathUtils.clamp((side ? 72 : 36) / aspect, 34, 100)
    const pitch = THREE.MathUtils.clamp(along(p, [0.2, 0.1, 0.5]) + d.pitch + d.hoverY * 0.04, 0.02, 0.9)
    const az = -1.3 + d.hoverX * 0.06   // camera on the port side (-Z), a little toward the bow
    const tx = Math.cos(pitch) * dist
    pos.set(Math.cos(az) * tx, Math.sin(pitch) * dist + 1.3, Math.sin(az) * tx)
    cur.lerp(pos, Math.min(1, dt * 5))
    camera.position.copy(cur)
    camera.lookAt(look)
    // park the boat beside the copy (desktop) or above it (phones): slide camera and target together, sideways / upwards
    const sx = side ? along(p, [0.17, -0.17, 0.17]) : 0
    const sy = side ? 0 : 0.2
    const vh = 2 * dist * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))
    camera.updateMatrix()
    right.setFromMatrixColumn(camera.matrix, 0)
    up.setFromMatrixColumn(camera.matrix, 1)
    shift.copy(right).multiplyScalar(-sx * vh * aspect).addScaledVector(up, -sy * vh)
    camera.position.add(shift)
    camera.lookAt(aim.copy(look).add(shift))
  })

  return (
    <group ref={rock}>
      <group ref={pivot}>
        <primitive object={scene} />
        <primitive object={wire} />
      </group>
    </group>
  )
}

/** a round patch of water under the boat, with glowing rims */
function SeaBase({ progress }: { progress: React.MutableRefObject<number> }) {
  const group = useRef<THREE.Group>(null)
  const normals = useMemo(() => rippleNormals(128, 9), [])
  const mat = useRef<THREE.MeshStandardMaterial>(null)
  useEffect(() => () => normals.dispose(), [normals])
  const rims: [number, number, number][] = [[12.2, 12.5, 0.95], [12.5, 13.6, 0.1], [14.2, 14.3, 0.4], [16.4, 16.45, 0.18]]
  const rimMats = useRef<(THREE.MeshBasicMaterial | null)[]>([])
  useFrame((_, dt) => {
    if (mat.current?.normalMap && !prefersReducedMotion()) mat.current.normalMap.offset.x += dt * 0.02
    // the water base belongs to the hero only: gone by the time the wireframe takes over
    const k = smooth(1 - progress.current * 1.6)
    if (group.current) group.current.visible = k > 0.01
    if (mat.current) mat.current.opacity = 0.62 * k
    rims.forEach(([, , o], i) => { const m = rimMats.current[i]; if (m) m.opacity = o * k })
  })
  return (
    <group ref={group}>
      <mesh rotation-x={-Math.PI / 2} renderOrder={1}>
        <circleGeometry args={[12.3, 96]} />
        <meshStandardMaterial ref={mat} color="#0a5a94" roughness={0.2} metalness={0.2} normalMap={normals} normalScale={[0.5, 0.5]} envMapIntensity={0.9} transparent opacity={0.62} depthWrite={false} />
      </mesh>
      {rims.map(([a, b, o], i) => (
        <mesh key={i} rotation-x={-Math.PI / 2} position-y={0.01} renderOrder={2}>
          <ringGeometry args={[a, b, 128]} />
          <meshBasicMaterial ref={(m) => { rimMats.current[i] = m }} color="#3fd4ff" transparent opacity={o} depthWrite={false} toneMapped={false} blending={THREE.AdditiveBlending} />
        </mesh>
      ))}
    </group>
  )
}

function Scene({ drive, progress }: { drive: React.MutableRefObject<Drive>; progress: React.MutableRefObject<number> }) {
  return (
    <>
      <hemisphereLight args={['#cfe4f5', '#1a3a52', 0.9]} />
      <directionalLight position={[60, 80, 40]} intensity={2.4} color="#fff1dc" />
      <directionalLight position={[-40, 20, -30]} intensity={1.1} color="#7fc8e8" />
      <Environment resolution={64} environmentIntensity={0.9}>
        <Lightformer form="rect" intensity={3} position={[0, 10, -10]} scale={[40, 10, 1]} />
        <Lightformer form="rect" intensity={1.5} position={[20, 4, 15]} scale={[30, 6, 1]} />
      </Environment>
      <Suspense fallback={null}><Boat drive={drive} progress={progress} /></Suspense>
      <SeaBase progress={progress} />
    </>
  )
}

export default function HeroVessel({ progress, onReady }: { progress: React.MutableRefObject<number>; onReady?: () => void }) {
  const drive = useRef<Drive>({ yaw: 0, vel: 0, pitch: 0, hoverX: 0, hoverY: 0, down: false, idle: 0, roll: 0 })
  const last = useRef({ x: 0, y: 0, t: 0 })
  const [dmin, dmax] = dprRange()
  useEffect(() => { onReady?.() }, [onReady])

  const down = (e: React.PointerEvent<HTMLDivElement>) => {
    const d = drive.current
    d.down = true; d.vel = 0; d.idle = 0
    last.current = { x: e.clientX, y: e.clientY, t: performance.now() }
    e.currentTarget.setPointerCapture(e.pointerId)
  }
  const move = (e: React.PointerEvent<HTMLDivElement>) => {
    const d = drive.current
    const r = e.currentTarget.getBoundingClientRect()
    if (e.pointerType === 'mouse') { d.hoverX = ((e.clientX - r.left) / r.width) * 2 - 1; d.hoverY = ((e.clientY - r.top) / r.height) * 2 - 1 }
    if (!d.down) return
    const now = performance.now()
    const dx = e.clientX - last.current.x
    const dy = e.clientY - last.current.y
    const dtm = Math.max(1, now - last.current.t) / 1000
    d.yaw += dx * 0.008
    d.vel = THREE.MathUtils.clamp((dx * 0.008) / dtm, -6, 6)
    if (e.pointerType === 'mouse') d.pitch = THREE.MathUtils.clamp(d.pitch + dy * 0.004, -0.15, 0.5)
    last.current = { x: e.clientX, y: e.clientY, t: now }
    d.idle = 0
  }
  const up = (e: React.PointerEvent<HTMLDivElement>) => {
    drive.current.down = false
    drive.current.idle = 0
    if (e.currentTarget.hasPointerCapture(e.pointerId)) e.currentTarget.releasePointerCapture(e.pointerId)
  }

  return (
    <div className="absolute inset-0 cursor-grab touch-pan-y select-none active:cursor-grabbing" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      onPointerLeave={() => { drive.current.hoverX = 0; drive.current.hoverY = 0 }} role="img" aria-label="Interactive 3D model of Express 2. Drag or swipe to rotate.">
      <Canvas dpr={[dmin, dmax]} camera={{ fov: 32, near: 0.5, far: 600, position: [20, 8, 12] }} gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }} style={{ touchAction: 'pan-y' }}>
        <Scene drive={drive} progress={progress} />
      </Canvas>
    </div>
  )
}

useGLTF.preload(MODEL)
