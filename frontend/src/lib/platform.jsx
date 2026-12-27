import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { KIND, api } from './api'

const Ctx = createContext(null)
const POLL_MS = 3000
// A restart takes a few seconds. Only after this many consecutive failed polls
// (on top of each poll's own retries) do we tell the user the backend is down.
const FAILURES_BEFORE_ERROR = 3

// One poller for the data every screen shares. Individual pages poll only
// their own detail endpoints, so the map is never rebuilt on every reading.
export function PlatformProvider({ children }) {
  const [summary, setSummary] = useState(null)
  const [zones, setZones] = useState([])
  const [notifications, setNotifications] = useState({ unread: 0, notifications: [] })
  const [error, setError] = useState(null)
  const [status, setStatus] = useState('loading')   // loading | ok | syncing | error
  const [version, setVersion] = useState(0)
  const zonesSig = useRef('')
  const failures = useRef(0)
  const inFlight = useRef(false)

  const refresh = useCallback(async () => {
    if (inFlight.current) return          // never stack polls on a slow backend
    inFlight.current = true
    try {
      const [s, z, n] = await Promise.all([
        api.get('/api/summary'), api.get('/api/monitoring-zones'), api.get('/api/notifications?limit=60'),
      ])
      setSummary(s)
      setNotifications(n)
      // Only replace the zone array when something visible changed.
      const sig = z.zones.map((x) => `${x.id}${x.state}${x.score}${x.sensor_live ? 1 : 0}${x.has_incident ? 1 : 0}${x.data_quality}`).join('|')
      if (sig !== zonesSig.current) {
        zonesSig.current = sig
        setZones(z.zones)
      }
      failures.current = 0
      setError(null)
      setStatus('ok')
    } catch (e) {
      failures.current += 1
      if (e.kind === KIND.STARTING || failures.current < FAILURES_BEFORE_ERROR) {
        setStatus('syncing')              // restarting, or a blip — say so, don't alarm
      } else {
        setStatus('error')
        setError(e.message)
      }
    } finally {
      inFlight.current = false
    }
  }, [])

  useEffect(() => {
    refresh()
    const t = setInterval(() => { if (!document.hidden) refresh() }, POLL_MS)
    const onVisible = () => { if (!document.hidden) refresh() }
    document.addEventListener('visibilitychange', onVisible)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', onVisible) }
  }, [refresh, version])

  const kick = useCallback(() => { refresh(); setVersion((v) => v + 1) }, [refresh])
  const value = useMemo(() => ({ summary, zones, notifications, error, status, syncing: status === 'syncing', refresh: kick }),
    [summary, zones, notifications, error, status, kick])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export const usePlatform = () => useContext(Ctx)

// Poll one endpoint while mounted.
export function usePoll(path, ms = 2500) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const busy = useRef(false)
  const misses = useRef(0)
  const load = useCallback(async () => {
    if (!path || busy.current) return
    busy.current = true
    try {
      setData(await api.get(path))
      misses.current = 0
      setError(null)
    } catch (e) {
      misses.current += 1
      // Keep showing the last good data while the backend is restarting.
      if (!e.transient || misses.current >= 3) setError(e.message)
    } finally {
      busy.current = false
    }
  }, [path])
  useEffect(() => {
    setData(null)
    misses.current = 0
    load()
    if (!ms) return undefined
    const t = setInterval(() => { if (!document.hidden) load() }, ms)
    return () => clearInterval(t)   // one interval per mount; navigation cannot multiply them
  }, [load, ms])
  return { data, error, reload: load }
}
