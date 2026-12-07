/** PerformanceManager — device capability helpers shared by every 3D module. */
export function hasWebGL(): boolean {
  try {
    const c = document.createElement('canvas')
    return !!(c.getContext('webgl2') || c.getContext('webgl'))
  } catch {
    return false
  }
}

export const prefersReducedMotion = (): boolean =>
  typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches

export const isMobileDevice = (): boolean =>
  typeof matchMedia !== 'undefined' && (matchMedia('(pointer: coarse)').matches || innerWidth < 768)

/** Adaptive device pixel ratio range [min, max]. */
export function dprRange(): [number, number] {
  return isMobileDevice() ? [1, 1.5] : [1, 2]
}
