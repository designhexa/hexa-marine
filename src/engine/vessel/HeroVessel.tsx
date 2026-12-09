import { Suspense, useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Environment, Lightformer, Sky, useGLTF } from '@react-three/drei'
import * as THREE from 'three'
import { dprRange, prefersReducedMotion } from '../core/performance'
import { Sea } from './VesselViewer'

/**
 * HeroVessel — Express 2 as a landing-page hero.
 * Drag (mouse) or swipe (touch) turns the boat with inertia; hovering tilts the view; it drifts
 * slowly when idle and rocks on the swell. Vertical swipes on touch screens still scroll the page.
 */
const WATERLINE = 1.68        // sea height above the model baseline (same value as vessels.json)
const MODEL = '/models/vessels/express-2.glb'

interface Drive { yaw: number; vel: number; pitch: number; hoverX: number; hoverY: number; down: boolean; idle: number; roll: number }

function Boat({ drive }: { drive: React.MutableRefObject<Drive> }) {
  const gltf = useGLTF(MODEL)
  const reduced = useMemo(prefersReducedMotion, [])
  const scene = useMemo(() => {
    const sc = gltf.scene.clone(true)
    sc.traverse((o) => {
      const m = o as THREE.Mesh
      if (!m.isMesh) return
      for (let p: THREE.Object3D | null = m; p; p = p.parent) {
        const part = p.userData?.part
        if (part === 'room' || part === 'furniture') m.visible = false   // interior is for the viewer, not the hero
      }
      m.material = Array.isArray(m.material) ? m.material.map((x) => x.clone()) : m.material.clone()
    })
    return sc
  }, [gltf.scene])
  useEffect(() => () => useGLTF.clear(MODEL), [])

  const pivot = useRef<THREE.Group>(null)
  const rock = useRef<THREE.Group>(null)
  const camera = useThree((s) => s.camera)
  const size = useThree((s) => s.size)
  const look = useMemo(() => new THREE.Vector3(0, -0.6, 0), [])

  useFrame(({ clock }, dt) => {
    const d = drive.current
    const t = clock.elapsedTime
    if (!d.down) {
      d.yaw += d.vel * dt
      d.vel *= Math.pow(0.04, dt)                       // inertia decay
      d.idle += dt
      if (!reduced && d.idle > 2.5) d.vel += (0.16 - d.vel) * Math.min(1, dt * 0.6)   // slow idle drift
    }
    d.roll += ((-d.vel * 0.06) - d.roll) * Math.min(1, dt * 4)   // lean into the turn
    if (pivot.current) pivot.current.rotation.y = d.yaw
    if (rock.current) {
      const a = reduced ? 0 : 1
      rock.current.rotation.z = d.roll + Math.sin(t * 0.9) * 0.012 * a
      rock.current.rotation.x = Math.sin(t * 0.7 + 1) * 0.008 * a
      rock.current.position.y = -WATERLINE + Math.sin(t * 1.1) * 0.05 * a
    }
    // camera orbits on a pitch set by drag + hover parallax
    const pitch = THREE.MathUtils.clamp(d.pitch + d.hoverY * 0.05, 0.03, 0.75)
    const portrait = size.width < size.height * 0.8
    const dist = portrait ? 66 : 37
    const az = 0.55 + d.hoverX * 0.06
    const tx = Math.cos(pitch) * dist
    camera.position.lerp(new THREE.Vector3(Math.cos(az) * tx, Math.sin(pitch) * dist + 1.6, Math.sin(az) * tx), Math.min(1, dt * 5))
    look.y = portrait ? -4.5 : -0.6
    camera.lookAt(look)
  })

  return (
    <group ref={rock}>
      <group ref={pivot}><primitive object={scene} /></group>
    </group>
  )
}

function Scene({ drive }: { drive: React.MutableRefObject<Drive> }) {
  return (
    <>
      <hemisphereLight args={['#cfe4f5', '#1a3a52', 0.9]} />
      <directionalLight position={[60, 80, 40]} intensity={2.4} color="#fff1dc" />
      <Environment resolution={64} environmentIntensity={0.9}>
        <Lightformer form="rect" intensity={3} position={[0, 10, -10]} scale={[40, 10, 1]} />
        <Lightformer form="rect" intensity={1.5} position={[20, 4, 15]} scale={[30, 6, 1]} />
      </Environment>
      <Sky distance={3000} sunPosition={[200, 38, -120]} turbidity={7} rayleigh={1.4} />
      <fog attach="fog" args={['#8fb4cc', 120, 900]} />
      <Suspense fallback={null}><Boat drive={drive} /></Suspense>
      <Sea night={false} exploded={false} isolated={false} />
    </>
  )
}

export default function HeroVessel({ onReady }: { onReady?: () => void }) {
  const drive = useRef<Drive>({ yaw: -0.6, vel: 0, pitch: 0.2, hoverX: 0, hoverY: 0, down: false, idle: 0, roll: 0 })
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
    if (e.pointerType === 'mouse') d.pitch = THREE.MathUtils.clamp(d.pitch + dy * 0.004, 0.03, 0.75)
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
      <Canvas dpr={[dmin, dmax]} camera={{ fov: 32, near: 0.5, far: 3000, position: [20, 8, 12] }} gl={{ antialias: true, powerPreference: 'high-performance' }}
        style={{ background: '#b4cde0', touchAction: 'pan-y' }}>
        <Scene drive={drive} />
      </Canvas>
    </div>
  )
}

useGLTF.preload(MODEL)
