import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { usePlatform, usePoll } from '../lib/platform'
import { api } from '../lib/api'
import { time, human } from '../lib/format'
import { RANK } from '../lib/states'
import ZoneMap from '../components/ZoneMap'
import EmergencyHelp from '../components/EmergencyHelp'
import Phone from '../components/Phone'
import Replay from '../components/Replay'
import { ErrorNote, Ladder, Loading, Sheet, StateBadge, Timeline, Trend } from '../components/primitives'
import { Agreement, Confidence, Confirmation, Exposure, Memory, Readings, Recommended, Thresholds, Why, Window } from '../components/Intel'

function ResponseGrid({ incident }) {
  const r = incident.response_status
  const rows = [['Residents', r.residents], ['Police', r.police], ['Disaster management', r.disaster_management], ['Response', r.response], ['Incident', r.incident]]
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 sm:grid-cols-5">
      {rows.map(([k, v]) => <div key={k}><dt className="lbl">{k}</dt><dd className="font-cond text-[15px] font-semibold">{v}</dd></div>)}
    </dl>
  )
}

export default function Location() {
  const { id } = useParams()
  const { zones, refresh } = usePlatform()
  const { data, error, reload } = usePoll(`/api/monitoring-zones/${id}`, 2500)
  const [replay, setReplay] = useState(false)
  if (error) return <ErrorNote message={error} onRetry={reload} />
  if (!data) return <Loading label="Loading location intelligence" />

  const { zone: z, assessment: a, reading, incident, warning } = data
  const brief = data.brief
  const emergency = a.state === 'EMERGENCY'
  const passed = data.memory.current_episode.map((m) => m.to)
  const startSensor = async (mode) => { await api.post(`/api/sensor-stream/${id}/start`, { mode, interval_seconds: 5 }); reload(); refresh() }
  const mapZones = zones.filter((x) => x.id === id)

  const header = (
    <header className={`mb-4 border ${emergency ? 'border-2 border-emergency' : 'border-rule'} bg-deck p-4`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="num text-[13px] text-mute">{z.code}, station {z.station.id} (simulated)</p>
          <h1 className="font-cond text-[30px] font-bold leading-tight">{z.name}</h1>
          <p className="text-soft">{z.district}, {z.state}</p>
        </div>
        <div className="text-right">
          <StateBadge state={a.state} size="lg" className="!px-4 !py-1.5 text-[26px]" />
          <div className="mt-1.5 text-[15px]"><Trend label={a.trend.label} direction={a.trend.direction} /></div>
          <div className="hint">Score {a.score}/100 (internal fused score)</div>
        </div>
      </div>
      <div className="mt-3"><Ladder state={a.state} passed={passed} /></div>
      <p className="mt-3 max-w-4xl text-[15px]">{a.explanation.sentence}</p>
    </header>
  )

  const incidentBlock = incident && (
    <Sheet title={`Incident ${incident.id}`} right={<div className="flex gap-2"><span className="tag">{incident.priority}</span>
      <span className={`tag ${incident.status === 'ACTIVE' ? 'border-emergency/60 text-emergency' : 'border-stable/60 text-stable'}`}>{incident.status.toLowerCase()}</span></div>}>
      <p className="text-[13px] text-soft">Cause: {incident.cause}</p>
      <div className="mt-3"><ResponseGrid incident={incident} /></div>
      {incident.sos && (
        <div className="mt-3 border-t border-rule pt-2">
          <div className="lbl mb-1">SOS {incident.sos.id} — simulated recipients</div>
          <ul className="grid gap-1 sm:grid-cols-3">
            {incident.sos.recipients.map((r) => <li key={r.id} className="text-[13px]">{r.name}: <b className="font-cond">{human(r.delivery_status)}</b></li>)}
          </ul>
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <Link to="/incidents" className="btn btn-go">Open in incident command</Link>
        <button className="btn" onClick={() => setReplay(!replay)}>{replay ? 'Hide replay' : '▶ Replay incident'}</button>
      </div>
      {replay && <div className="mt-3"><Replay incidentId={incident.id} /></div>}
    </Sheet>
  )

  const zoneMap = (
    <Sheet title="Affected area" bodyClass="" right={<span className="hint">{a.impact.boundary.kind}, ~{a.impact.boundary.area_km2} km² (prototype estimate)</span>}>
      <ZoneMap zones={mapZones} className="h-[300px]" extraPolygon={a.impact.boundary.polygon} extraState={a.state}
        overlays={['safe', 'settlements', 'warnings', 'stations']} focus={{ lat: z.lat, lon: z.lon, zoom: 12 }} />
    </Sheet>
  )

  const warningBlock = warning && (
    <Sheet title="Public warning status" right={<span className="tag border-rain/40 text-rain">Simulated</span>}>
      <div className="grid gap-4 md:grid-cols-[1fr_280px]">
        <div>
          <p className="font-cond text-[18px] font-bold text-emergency">{warning.headline}</p>
          <p className="font-medium">{warning.area}</p>
          <p className="mt-1 text-[13px]">{warning.message}</p>
          <dl className="mt-2 grid grid-cols-[110px_1fr] gap-y-0.5 text-[13px]">
            <dt className="text-soft">Alert ID</dt><dd className="num">{warning.id}</dd>
            <dt className="text-soft">Issued</dt><dd className="num">{time(warning.issued_at)}</dd>
            <dt className="text-soft">Area</dt><dd>{warning.area_detail}</dd>
            <dt className="text-soft">Delivery</dt><dd>{human(warning.delivery_status)}</dd>
          </dl>
          <div className="mt-3"><Timeline items={warning.dissemination.map((d) => ({ ...d, category: 'warning' }))} /></div>
          <p className="hint mt-2">{warning.notice}</p>
        </div>
        <Phone warning={warning} />
      </div>
    </Sheet>
  )

  const environmental = (
    <>
      <div className="grid gap-4 lg:grid-cols-2">
        <Sheet title="Triggers — multi-signal confirmation"><Confirmation a={a} /></Sheet>
        <Sheet title="Location threshold status"><Thresholds a={a} /></Sheet>
      </div>
      <Sheet title="Readings" right={<div className="flex flex-wrap gap-1.5">
        {['NORMAL', 'RAIN_EVENT', 'SATURATION_EVENT', 'DEFORMATION_EVENT', 'CRITICAL_COMBINED'].map((m) => (
          <button key={m} className={`btn px-2 py-1 text-[12px] ${data.station?.mode === m && data.station?.status === 'CONNECTED_SIMULATED' ? 'btn-go' : ''}`} onClick={() => startSensor(m)}>{human(m)}</button>
        ))}</div>}>
        <p className="mb-2 text-[13px]">Simulated sensor {data.station ? `${data.station.status_label.toLowerCase()}, mode ${data.station.mode_label.toLowerCase()}` : 'idle — choose a mode to start a stream'}.</p>
        <Readings reading={reading} trends={a.parameter_trends} station={data.station} />
      </Sheet>
      <div className="grid gap-4 lg:grid-cols-2">
        <Sheet title="Why this warning?"><Why a={a} /></Sheet>
        <div className="space-y-4">
          <Sheet title="Confidence and evidence"><Confidence a={a} /></Sheet>
          <Sheet title="Estimated warning window"><Window a={a} /></Sheet>
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Sheet title="Data quality and cross-validation"><Agreement a={a} /></Sheet>
        <Sheet title="Terrain and susceptibility (engine A)">
          <dl className="grid grid-cols-2 gap-y-1.5 text-[13px]">
            <dt className="text-soft">Susceptibility</dt><dd className="font-cond font-semibold">{z.susceptibility.class} ({z.susceptibility.index})</dd>
            <dt className="text-soft">Slope</dt><dd>{z.slope_deg}°, aspect {z.aspect}</dd>
            <dt className="text-soft">Elevation</dt><dd>{z.elevation_m} m</dd>
            <dt className="text-soft">Geology</dt><dd>{z.geology}</dd>
            <dt className="text-soft">Land cover</dt><dd>{z.land_cover}</dd>
            <dt className="text-soft">Recorded events</dt><dd>{z.historical_events || 'None recorded'}</dd>
          </dl>
          <p className="hint mt-2">{z.susceptibility.method}.</p>
        </Sheet>
      </div>
    </>
  )

  return (
    <div className="p-4 lg:p-5">
      {header}
      <div className="space-y-4">
        {emergency ? (
          <>
            <EmergencyHelp zone={brief} risk={a.state} onChange={() => { reload(); refresh() }} />
            {warningBlock}
            {incidentBlock}
            {zoneMap}
            <Sheet title="Prototype recommended response"><Recommended rec={data.recommended} /></Sheet>
            {incident && <Sheet title="Incident timeline"><Timeline items={incident.timeline} newest /></Sheet>}
            {environmental}
          </>
        ) : (
          <>
            {incidentBlock}
            <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
              {zoneMap}
              <Sheet title="Risk escalation memory"><Memory memory={data.memory} /></Sheet>
            </div>
            {environmental}
            {RANK[a.state] >= 1 && <Sheet title="Prototype recommended response"><Recommended rec={data.recommended} /></Sheet>}
            <EmergencyHelp zone={brief} risk={a.state} onChange={() => { reload(); refresh() }} />
          </>
        )}
        <div className="grid gap-4 lg:grid-cols-2">
          <Sheet title="Exposure and downstream impact"><Exposure zone={z} a={a} /></Sheet>
          <div className="space-y-4">
            {emergency && <Sheet title="Risk escalation memory"><Memory memory={data.memory} /></Sheet>}
            <Sheet title="History — last 30 days (prototype simulated)">
              <table className="w-full text-[12.5px]">
                <thead><tr className="text-left text-mute"><th className="py-1 font-normal">Date</th><th className="font-normal">24 h</th><th className="font-normal">7 d</th><th className="font-normal">30 d</th><th className="font-normal">90 d</th></tr></thead>
                <tbody className="num">
                  {data.history.slice(-10).reverse().map((h) => (
                    <tr key={h.date} className="border-t border-rule"><td className="py-1">{h.date}</td><td>{h.rainfall_24h}</td><td>{h.rainfall_7d}</td><td>{h.rainfall_30d}</td><td>{h.rainfall_90d}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="hint mt-1">Rainfall in mm. Deterministic simulated series.</p>
            </Sheet>
          </div>
        </div>
      </div>
    </div>
  )
}
