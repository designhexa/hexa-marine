export interface Hotspot {
  id: string
  name: string
  target: string
  position: [number, number, number] // Blender frame: X bow+, Y port+, Z up
  camera: { position: [number, number, number]; target: [number, number, number] }
  function: string
  description: string
  specs: Record<string, string>
  image: string | null
}

export interface Room {
  id: string
  name: string
  deck: string
  category: string
  x: [number, number]
  y: [number, number]
  z0: number
  height: number
  function: string
}

export interface VesselMetadata {
  meta: { vessel: string; type: string; yearBuilt: number; disclaimer: string; units: string }
  dimensions: { loa: number; breadth: number; depth: number; draft: number }
  deckElevations: Record<string, number>
  rooms: Room[]
  equipment: { id: string; name: string; kind: string; deck: string }[]
  model: { glb: string; preview: string; rootName: string; hierarchy: string[] }
}

export interface VesselConfig {
  id: string
  name: string
  type: string
  glb: string | null
  preview: string | null
  metadata: string | null
}
