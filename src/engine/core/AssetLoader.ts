import { useEffect, useState } from 'react'

/** Fetch a JSON config (vessel metadata, hotspots, facilities...). */
export function useJson<T>(url: string | null | undefined): { data: T | null; error: string | null } {
  const [state, setState] = useState<{ data: T | null; error: string | null }>({ data: null, error: null })
  useEffect(() => {
    if (!url) return
    let alive = true
    fetch(url)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status} ${url}`))))
      .then((data: T) => alive && setState({ data, error: null }))
      .catch((e: Error) => alive && setState({ data: null, error: e.message }))
    return () => {
      alive = false
    }
  }, [url])
  return state
}
