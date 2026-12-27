import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Layers, X } from 'lucide-react'
import { usePlatform, usePoll } from '../lib/platform'
import { RANK, STATES } from '../lib/states'
import { n } from '../lib/format'
import ZoneMap, { LayerPanel } from '../components/ZoneMap'
import { Ladder, Meter, StateBadge, Trend } from '../components/primitives'
import { Recommended } from '../components/Intel'

const STATE_NAMES = ['Arunachal Pradesh', 'Assam', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Sikkim', 'Tripura']

function Panel({ id, onClose }) {
  const { data } = usePoll(`/api/monitoring-zones/${id}`, 3000)
  if (!data) return <p className="p-4 hint">Loading location intelligence…</p>
  const { zone: z, assessment: a, reading: r, incident, warning } = data
  const passed = data.memory.current_episode.map((m) => m.to)
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-start justify-between gap-2 border-b border-rule p-3.5">
        <div className="min-w-0">
          <h2 className="font-cond text-[19px] font-bold leading-tight">{z.name}</h2>
          <p className="hint">{z.district}, {z.state} — {z.code}, {z.station.id}</p>
        </div>
        <button className="btn px-2" onClick={onClose} aria-label="Close panel"><X className="h-4 w-4" /></button>
      </header>
      <div className="flex-1 space-y-4 overflow-y-auto p-3.5 text-[13px]">
        <div>
          <div className="flex items-center gap-3"><StateBadge state={a.state} size="lg" /><Trend label={a.trend.label} direction={a.trend.direction} /></div>
          <div className="mt-2"><Ladder state={a.state} passed={passed} /></div>
          <p className="mt-2 text-soft">{a.explanation.sentence}</p>
        </div>
        <dl className="grid grid-cols-2 gap-x-3 gap-y-2">
          <div><dt className="lbl">Rainfall 24 h</dt><dd className="num text-base">{n(r.rainfall_24h)} mm</dd></div>
          <div><dt className="lbl">Soil wetness</dt><dd className="num text-base">{n(r.soil_moisture)}%</dd></div>
          <div><dt className="lbl">Deformation (simulated)</dt><dd className="num text-base">{n(r.displacement_velocity, 3)} mm/h</dd></div>
          <div><dt className="lbl">Susceptibility</dt><dd className="font-cond text-base font-semibold">{z.susceptibility.class}</dd></div>
          <div><dt className="lbl">Prototype confidence</dt><dd className="num text-base">{a.confidence.value}%, {a.confidence.evidence_quality.toLowerCase()}</dd></div>
          <div><dt className="lbl">Data quality</dt><dd className="text-base">{data.brief.data_quality.toLowerCase()}</dd></div>
          <div><dt className="lbl">Exposure (prototype)</dt><dd className="num text-base">~{z.exposure.population_estimate.toLocaleString()}</dd></div>
          <div><dt className="lbl">Risk zone</dt><dd className="num text-base">~{a.impact.boundary.area_km2} km²</dd></div>
        </dl>
        <div className="space-y-2">
          <div className="lbl">Threshold status</div>
          <Meter label="Rainfall" value={a.thresholds.rainfall} />
          <Meter label="Wetness" value={a.thresholds.wetness} />
          <Meter label="Deformation" value={a.thresholds.deformation} />
        </div>
        <div>
          <div className="lbl">Active warning</div>
          <div>{warning ? `${warning.id} — ${warning.delivery_status.replace(/_/g, ' ').toLowerCase()}` : 'None'}</div>
          <div className="lbl mt-2">Active incident</div>
          <div>{incident ? `${incident.id} — ${incident.status.toLowerCase()}, ${incident.priority}` : 'None'}</div>
        </div>
        <div><div className="lbl mb-1">Recommended action</div><Recommended rec={data.recommended} /></div>
      </div>
      <footer className="border-t border-rule p-3"><Link to={`/location/${z.id}`} className="btn btn-go w-full">Open full location intelligence</Link></footer>
    </div>
  )
}

export default function RiskIntelligence() {
  const { zones } = usePlatform()
  const { data: teams } = usePoll('/api/response-teams', 5000)
  const [mode, setMode] = useState('risk')
  const [overlays, setOverlays] = useState(['evacuation', 'warnings', 'incidents', 'safe', 'teams'])
  const [selected, setSelected] = useState(null)
  const [layersOpen, setLayersOpen] = useState(true)
  const [state, setState] = useState('')
  const [minRank, setMinRank] = useState(0)
  const [q, setQ] = useState('')

  const shown = useMemo(() => zones.filter((z) => (!state || z.state_name === state) && RANK[z.state] >= minRank &&
    (!q || `${z.name} ${z.code} ${z.district}`.toLowerCase().includes(q.toLowerCase()))), [zones, state, minRank, q])
  const focus = selected ? zones.find((z) => z.id === selected) : null

  return (
    <div className="relative flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-2 border-b border-rule bg-deck px-3 py-2">
        <h1 className="mr-2 font-cond text-[19px] font-bold">Risk intelligence</h1>
        <label className="sr-only" htmlFor="ri-state">State</label>
        <select id="ri-state" className="field w-auto" value={state} onChange={(e) => setState(e.target.value)}>
          <option value="">All states</option>{STATE_NAMES.map((s) => <option key={s}>{s}</option>)}
        </select>
        <label className="sr-only" htmlFor="ri-rank">Minimum state</label>
        <select id="ri-rank" className="field w-auto" value={minRank} onChange={(e) => setMinRank(+e.target.value)}>
          {STATES.map((s, i) => <option key={s} value={i}>{i === 0 ? 'All risk states' : `${s} and above`}</option>)}
        </select>
        <input className="field w-48" placeholder="Search zone, code, district" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search zones" />
        <span className="num text-[13px] text-soft">{shown.length} zones</span>
        <button className="btn ml-auto" onClick={() => setLayersOpen(!layersOpen)} aria-expanded={layersOpen}><Layers className="h-4 w-4" />Layers</button>
      </div>
      <div className="relative min-h-[480px] flex-1">
        <div className="absolute inset-0">
          <ZoneMap zones={shown} mode={mode} overlays={overlays} selectedId={selected} onSelect={setSelected}
            teams={teams?.teams || []} className="h-full w-full" minHeight={360}
            focus={focus ? { lat: focus.lat, lon: focus.lon, zoom: 10 } : null} />
        </div>
        {layersOpen && (
          <div className="absolute right-3 top-3 z-[600] max-h-[calc(100%-24px)] w-56 overflow-y-auto border border-rule bg-deck/95 p-3">
            <LayerPanel mode={mode} setMode={setMode} overlays={overlays} setOverlays={setOverlays} />
          </div>
        )}
        {selected && (
          <aside className="absolute inset-y-0 left-0 z-[700] w-full max-w-sm border-r border-rule bg-deck" aria-label="Location intelligence panel">
            <Panel id={selected} onClose={() => setSelected(null)} />
          </aside>
        )}
      </div>
    </div>
  )
}
