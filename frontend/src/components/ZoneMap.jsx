import { useEffect, useMemo, useRef, useState } from 'react'
import L from '../lib/leafletGlobal'
import 'leaflet.markercluster'
import { CircleMarker, MapContainer, Marker, Polygon, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { RANK, STATES, SUSCEPTIBILITY_HEX, style } from '../lib/states'

const CENTER = [26.2, 92.9]

// Colour modes for the zone markers (one at a time) ------------------------
const SCALE = {
  rainfall: { key: 'rainfall_24h', stops: [[0, '#2F5D73'], [40, '#3F86A6'], [80, '#6DB6D6'], [140, '#BDE6F5']], unit: 'mm / 24 h' },
  wetness: { key: 'soil_moisture', stops: [[0, '#6B5B3E'], [50, '#8F7A45'], [65, '#5E9A8C'], [80, '#86CBE0']], unit: '% soil moisture' },
  deformation: { key: 'displacement_velocity', stops: [[0, '#4A4566'], [0.3, '#6C5B9E'], [0.8, '#9A72CF'], [1.5, '#D49BF2']], unit: 'mm/h (simulated)' },
}
export const MODES = [
  { key: 'risk', label: 'Current risk' },
  { key: 'susceptibility', label: 'Susceptibility' },
  { key: 'rainfall', label: 'Rainfall' },
  { key: 'wetness', label: 'Soil wetness' },
  { key: 'deformation', label: 'Deformation' },
]
export const OVERLAYS = [
  { key: 'stations', label: 'Sensor stations' },
  { key: 'settlements', label: 'Settlements' },
  { key: 'roads', label: 'Roads' },
  { key: 'evacuation', label: 'Evacuation zones' },
  { key: 'safe', label: 'Safe zones' },
  { key: 'warnings', label: 'Active warnings' },
  { key: 'incidents', label: 'Active SOS incidents' },
  { key: 'teams', label: 'Response teams' },
]

function scaled(mode, z) {
  const sc = SCALE[mode]
  const v = z[sc.key] ?? 0
  let c = sc.stops[0][1]
  let r = 0
  sc.stops.forEach(([t, col], i) => { if (v >= t) { c = col; r = i } })
  return { color: c, rank: r }
}

function look(mode, z) {
  if (mode === 'risk') return { color: style(z.state).hex, rank: RANK[z.state] }
  if (mode === 'susceptibility') {
    const order = ['LOW', 'MODERATE', 'HIGH', 'VERY HIGH']
    return { color: SUSCEPTIBILITY_HEX[z.susceptibility], rank: order.indexOf(z.susceptibility) }
  }
  return scaled(mode, z)
}

function pin(mode, z, selected) {
  const { color, rank } = look(mode, z)
  const size = 10 + rank * 3 + (selected ? 4 : 0)
  const cls = ['zone-pin', z.sensor_live ? 'live' : '', mode === 'risk' && z.state === 'EMERGENCY' ? 'beat' : ''].join(' ')
  const ring = selected ? 'outline:2px solid #E7F0EE;outline-offset:2px;' : ''
  return {
    rank,
    icon: L.divIcon({
      className: '',
      html: `<div class="${cls}" style="width:${size}px;height:${size}px;background:${color};${ring}"></div>`,
      iconSize: [size, size],
      iconAnchor: [size / 2, size / 2],
    }),
    color,
  }
}

// Markers live in a cluster group that is updated in place, so a new sensor
// reading re-styles one marker instead of rebuilding 160.
function ClusterLayer({ zones, mode, selectedId, onSelect }) {
  const map = useMap()
  const groupRef = useRef(null)
  const markers = useRef(new Map())
  const select = useRef(onSelect)
  select.current = onSelect

  useEffect(() => {
    const group = L.markerClusterGroup({
      showCoverageOnHover: false,
      maxClusterRadius: 44,
      spiderfyOnMaxZoom: true,
      disableClusteringAtZoom: 10,
      iconCreateFunction: (cluster) => {
        const kids = cluster.getAllChildMarkers()
        const top = kids.reduce((w, m) => (m.options.rank > w.options.rank ? m : w), kids[0])
        const n = cluster.getChildCount()
        const size = n < 10 ? 28 : n < 30 ? 34 : 40
        return L.divIcon({
          className: '',
          html: `<div class="cluster-pin" style="width:${size}px;height:${size}px;background:${top.options.color}" aria-label="${n} zones">${n}</div>`,
          iconSize: [size, size],
        })
      },
    })
    groupRef.current = group
    map.addLayer(group)
    return () => { map.removeLayer(group); markers.current.clear() }
  }, [map])

  useEffect(() => {
    const group = groupRef.current
    if (!group) return
    const seen = new Set()
    const changed = []
    zones.forEach((z) => {
      seen.add(z.id)
      const sig = `${mode}|${z.state}|${z.score}|${z.susceptibility}|${z.rainfall_24h}|${z.soil_moisture}|${z.displacement_velocity}|${z.sensor_live}|${z.id === selectedId}`
      const p = pin(mode, z, z.id === selectedId)
      const existing = markers.current.get(z.id)
      if (!existing) {
        const m = L.marker([z.lat, z.lon], { icon: p.icon, rank: p.rank, color: p.color, keyboard: true, title: `${z.name}, ${z.state_name}: ${z.state}` })
        m.bindTooltip(`<b>${z.name}</b><br>${z.district}, ${z.state_name}<br>${z.state} — ${z.trend}`, { direction: 'top', offset: [0, -6] })
        m.on('click', () => select.current?.(z.id))
        markers.current.set(z.id, { m, sig })
        group.addLayer(m)
      } else if (existing.sig !== sig) {
        existing.m.options.rank = p.rank
        existing.m.options.color = p.color
        existing.m.setIcon(p.icon)
        existing.m.setTooltipContent(`<b>${z.name}</b><br>${z.district}, ${z.state_name}<br>${z.state} — ${z.trend}`)
        existing.sig = sig
        changed.push(existing.m)
      }
    })
    markers.current.forEach((v, id) => {
      if (!seen.has(id)) { group.removeLayer(v.m); markers.current.delete(id) }
    })
    if (changed.length) group.refreshClusters(changed)
  }, [zones, mode, selectedId])

  return null
}

// Leaflet measures its container once, at creation. When the map is mounted
// inside a route that lays out afterwards (or the panel/layer drawer opens), the
// container size changes and tiles stop covering it. Re-measure on every change.
function AutoResize() {
  const map = useMap()
  useEffect(() => {
    const el = map.getContainer()
    const fix = () => map.invalidateSize({ animate: false })
    const raf = requestAnimationFrame(fix)
    const t = setTimeout(fix, 250)
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(fix) : null
    ro?.observe(el)
    window.addEventListener('resize', fix)
    return () => { cancelAnimationFrame(raf); clearTimeout(t); ro?.disconnect(); window.removeEventListener('resize', fix) }
  }, [map])
  return null
}

function Focus({ focus }) {
  const map = useMap()
  useEffect(() => {
    if (focus) map.flyTo([focus.lat, focus.lon], focus.zoom || 11, { duration: 0.8 })
  }, [focus?.lat, focus?.lon, focus?.zoom, map])
  return null
}

const incidentIcon = L.divIcon({
  className: '',
  html: '<div style="width:0;height:0;border-left:9px solid transparent;border-right:9px solid transparent;border-bottom:16px solid #FF3347;filter:drop-shadow(0 0 1px #0F1D1F)"></div>',
  iconSize: [18, 16], iconAnchor: [9, 26],
})
const teamIcon = (status) => L.divIcon({
  className: '',
  html: `<div style="width:12px;height:12px;background:${status === 'ON_SCENE' ? '#35A266' : '#86CBE0'};border:2px solid #0F1D1F;transform:rotate(45deg)"></div>`,
  iconSize: [12, 12],
})

const valid = (z) => Number.isFinite(z?.lat) && Number.isFinite(z?.lon) &&
  z.lat >= -90 && z.lat <= 90 && z.lon >= -180 && z.lon <= 180

export default function ZoneMap({
  zones = [], mode = 'risk', overlays = [], selectedId, onSelect, teams = [], focus,
  className = 'h-[520px]', minHeight = 280, extraPolygon, extraState,
}) {
  const on = (k) => overlays.includes(k)
  const [tiles, setTiles] = useState('loading')
  const tileErrors = useRef(0)
  // A zone with a broken coordinate is skipped, not allowed to break the map.
  const safeZones = useMemo(() => {
    const good = zones.filter(valid)
    if (good.length !== zones.length) {
      console.warn(`ZoneMap: ${zones.length - good.length} zone(s) skipped for invalid coordinates`)
    }
    return good
  }, [zones])
  const elevated = useMemo(() => safeZones.filter((z) => z.overlay), [safeZones])
  const live = useMemo(() => safeZones.filter((z) => z.sensor_live || z.data_quality !== 'ONLINE'), [safeZones])
  const byId = useMemo(() => Object.fromEntries(safeZones.map((z) => [z.id, z])), [safeZones])

  return (
    // `position` is set inline so a caller's sizing classes can never override it,
    // and a minimum height guarantees Leaflet is measured against real pixels.
    <div className={className} style={{ position: 'relative', minHeight }}>
      <MapContainer center={CENTER} zoom={6} minZoom={5} maxZoom={15} className="h-full w-full" style={{ minHeight }} preferCanvas>
        <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          eventHandlers={{
            tileload: () => setTiles('ok'),
            tileerror: () => { tileErrors.current += 1; if (tileErrors.current > 6) setTiles((t) => (t === 'ok' ? t : 'failed')) },
          }} />
        <AutoResize />
        <ClusterLayer zones={safeZones} mode={mode} selectedId={selectedId} onSelect={onSelect} />
        <Focus focus={focus} />

        {on('evacuation') && elevated.map((z) => (
          <Polygon key={`e${z.id}`} positions={z.overlay.polygon}
            pathOptions={{ color: style(z.state).hex, weight: 1.5, fillOpacity: 0.14 }}>
            <Tooltip sticky>{z.overlay.kind}, ~{z.overlay.area_km2} km² (prototype estimate)</Tooltip>
          </Polygon>
        ))}
        {on('warnings') && zones.filter((z) => z.has_warning && z.overlay).map((z) => (
          <Polygon key={`w${z.id}`} positions={z.overlay.polygon}
            pathOptions={{ color: '#FF3347', weight: 3, dashArray: '6 5', fill: false }}>
            <Tooltip sticky>Simulated public warning area — {z.name}</Tooltip>
          </Polygon>
        ))}
        {extraPolygon && (
          <Polygon positions={extraPolygon} pathOptions={{ color: style(extraState).hex, weight: 2, fillOpacity: 0.18 }} />
        )}
        {on('safe') && elevated.flatMap((z) => z.overlay.safe_zones.map((s) => (
          <CircleMarker key={s.id} center={[s.lat, s.lon]} radius={6}
            pathOptions={{ color: '#0F1D1F', weight: 2, fillColor: '#35A266', fillOpacity: 1 }}>
            <Tooltip>{s.name} — capacity ~{s.capacity_estimate} (prototype)</Tooltip>
          </CircleMarker>
        )))}
        {on('settlements') && elevated.flatMap((z) => z.overlay.settlements.map((s) => (
          <CircleMarker key={`${z.id}${s.name}`} center={[s.lat, s.lon]} radius={4}
            pathOptions={{ color: '#E7F0EE', weight: 1, fillColor: '#E7F0EE', fillOpacity: 0.7 }}>
            <Tooltip>{s.name} — ~{s.population_estimate.toLocaleString()} people (prototype estimate)</Tooltip>
          </CircleMarker>
        )))}
        {on('roads') && elevated.map((z) => (
          <CircleMarker key={`r${z.id}`} center={[z.lat, z.lon]} radius={0} pathOptions={{ opacity: 0 }}>
            <Tooltip permanent direction="bottom" offset={[0, 10]} className="map-label">{z.overlay.roads.join(', ')}</Tooltip>
          </CircleMarker>
        ))}
        {on('stations') && live.map((z) => (
          <CircleMarker key={`s${z.id}`} center={[z.lat, z.lon]} radius={13}
            pathOptions={{ color: z.sensor_live ? '#86CBE0' : z.data_quality === 'OFFLINE' ? '#E2453B' : '#D8B42A', weight: 1.5, dashArray: '3 3', fill: false }}>
            <Tooltip>{z.station_id}: {z.sensor_live ? 'streaming (simulated)' : `data ${z.data_quality.toLowerCase()}`}</Tooltip>
          </CircleMarker>
        ))}
        {on('incidents') && zones.filter((z) => z.has_incident).map((z) => (
          <Marker key={`i${z.id}`} position={[z.lat, z.lon]} icon={incidentIcon} eventHandlers={{ click: () => onSelect?.(z.id) }}>
            <Tooltip>Active incident — {z.name}</Tooltip>
          </Marker>
        ))}
        {on('teams') && teams.filter((t) => t.zone_id && t.status !== 'COMPLETED' && byId[t.zone_id]).map((t, i) => {
          const z = byId[t.zone_id]
          const a = (i * 70 * Math.PI) / 180
          return (
            <Marker key={t.id} position={[z.lat + 0.012 * Math.cos(a), z.lon + 0.012 * Math.sin(a)]} icon={teamIcon(t.status)}>
              <Tooltip>{t.name}: {t.status.replace('_', ' ').toLowerCase()} (simulated)</Tooltip>
            </Marker>
          )
        })}
      </MapContainer>
      {tiles === 'failed' && (
        <div className="pointer-events-none absolute inset-x-0 top-0 z-[500] bg-watch/15 px-3 py-2 text-[12.5px] text-watch" role="status">
          Map tiles could not be loaded — check the internet connection. Zone markers and all risk data still work.
        </div>
      )}
      <Legend mode={mode} />
    </div>
  )
}

function Legend({ mode }) {
  let rows
  if (mode === 'risk') rows = STATES.map((s) => [style(s).hex, s])
  else if (mode === 'susceptibility') rows = Object.entries(SUSCEPTIBILITY_HEX).map(([k, c]) => [c, k])
  else rows = SCALE[mode].stops.map(([t, c]) => [c, `≥ ${t}`])
  return (
    <div className="pointer-events-none absolute bottom-6 left-2 z-[500] border border-rule bg-night/90 px-2.5 py-2 text-[11px]">
      <div className="mb-1 text-soft">{MODES.find((m) => m.key === mode)?.label}{SCALE[mode] ? ` (${SCALE[mode].unit})` : ''}</div>
      {rows.map(([c, l]) => (
        <div key={l} className="flex items-center gap-1.5 font-cond"><span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />{l}</div>
      ))}
      <div className="mt-1 text-mute">Prototype zones</div>
    </div>
  )
}

export function LayerPanel({ mode, setMode, overlays, setOverlays }) {
  const toggle = (k) => setOverlays(overlays.includes(k) ? overlays.filter((x) => x !== k) : [...overlays, k])
  return (
    <fieldset className="space-y-3 text-[13px]">
      <div>
        <legend className="lbl mb-1">Colour zones by</legend>
        {MODES.map((m) => (
          <label key={m.key} className="flex cursor-pointer items-center gap-2 py-0.5">
            <input type="radio" name="mapmode" checked={mode === m.key} onChange={() => setMode(m.key)} className="accent-[#86CBE0]" />
            {m.label}
          </label>
        ))}
      </div>
      <div>
        <div className="lbl mb-1">Overlays</div>
        {OVERLAYS.map((o) => (
          <label key={o.key} className="flex cursor-pointer items-center gap-2 py-0.5">
            <input type="checkbox" checked={overlays.includes(o.key)} onChange={() => toggle(o.key)} className="accent-[#86CBE0]" />
            {o.label}
          </label>
        ))}
        <p className="hint mt-1">Overlays appear for zones at PREPARE or above, or with an active incident.</p>
      </div>
    </fieldset>
  )
}
