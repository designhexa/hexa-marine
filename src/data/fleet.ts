import data from './vessels.json'
import type { DeckDef } from '../engine/vessel/VesselViewer'

export interface FleetVessel {
  id: string
  name: string
  type: string
  loa: number
  breadth: number
  depth: number
  draft: number
  yearBuilt: number | null
  callSign?: string
  source?: string
  model: string | null
  preview?: string
  metadata?: string
  ga?: string
  /** height of the drawn sea above the model baseline; defaults to draft */
  waterline?: number
  explodeGap?: number
  decks?: DeckDef[]
}

export const fleet = data.vessels as FleetVessel[]
export const fleetDisclaimer = data.disclaimer
export const modelled = fleet.filter((v) => v.model)
export const findVessel = (id?: string) => modelled.find((v) => v.id === id) ?? modelled[0]
