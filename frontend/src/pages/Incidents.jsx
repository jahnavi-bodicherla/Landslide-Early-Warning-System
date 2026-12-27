import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { MapContainer, Marker, TileLayer } from 'react-leaflet'
import L from '../lib/leafletGlobal'
import { usePlatform, usePoll } from '../lib/platform'
import { api } from '../lib/api'
import { dateTime, human, time } from '../lib/format'
import Replay from '../components/Replay'
import { Loading, PageHead, Sheet, StateBadge, Tabs, Timeline } from '../components/primitives'
import { Recommended } from '../components/Intel'

const STEPS = ['GENERATED', 'SENT', 'RECEIVED', 'ACKNOWLEDGED', 'RESPONSE_INITIATED', 'RESOLVED']
const pinIcon = L.divIcon({ className: '', html: '<div style="width:14px;height:14px;background:#FF3347;border:2px solid #fff;border-radius:50%"></div>', iconSize: [14, 14] })

function SOSLifecycle({ sos, onAction }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-[12.5px]">
        <thead><tr className="text-left text-mute"><th className="py-1 font-normal">Simulated recipient</th>{STEPS.map((s) => <th key={s} className="px-1 font-normal">{human(s)}</th>)}<th /></tr></thead>
        <tbody>
          {sos.recipients.map((r) => {
            const idx = STEPS.indexOf(r.delivery_status)
            return (
              <tr key={r.id} className="border-t border-rule">
                <td className="py-1.5 pr-2">{r.name}</td>
                {STEPS.map((s, i) => <td key={s} className="px-1"><span className={`block h-2 ${i <= idx ? 'bg-stable' : 'bg-rule'}`} title={i <= idx ? 'reached' : 'not yet'} /></td>)}
                <td className="pl-2 text-right">
                  {r.delivery_status === 'RECEIVED' && <button className="btn px-2 py-0.5 text-[12px]" onClick={() => onAction('acknowledge', r.id)}>Acknowledge</button>}
                  {r.delivery_status === 'ACKNOWLEDGED' && <button className="btn px-2 py-0.5 text-[12px]" onClick={() => onAction('respond', r.id)}>Start response</button>}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function RequestView({ r, onAction }) {
  return (
    <div className="border border-emergency/50 p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="font-cond text-[16px] font-bold text-emergency">Emergency request</div>
          <div className="num text-[12px] text-mute">{r.id}, via {r.channel.replace(/_/g, ' ').toLowerCase()}</div>
        </div>
        <StateBadge state={r.risk_state} size="sm" />
      </div>
      <div className="mt-2 grid gap-3 md:grid-cols-[1fr_220px]">
        <dl className="grid grid-cols-[112px_1fr] gap-y-0.5 text-[13px]">
          <dt className="text-soft">Reporter</dt><dd>{r.reporter}</dd>
          <dt className="text-soft">Incident</dt><dd>{r.incident_type}</dd>
          <dt className="text-soft">Location</dt><dd>{r.zone_name}, {r.state}</dd>
          <dt className="text-soft">Coordinates</dt><dd className="num">{r.location ? `${r.location.lat.toFixed(4)}, ${r.location.lon.toFixed(4)}` : 'Not attached'}</dd>
          <dt className="text-soft">Nearest zone</dt><dd className="num">{r.zone_code}</dd>
          <dt className="text-soft">Time</dt><dd className="num">{time(r.timestamp)}</dd>
          <dt className="text-soft">Call</dt><dd>{r.call_status ? human(r.call_status) : '—'}</dd>
          <dt className="text-soft">Message</dt><dd>{r.message_status ? human(r.message_status) : '—'}</dd>
          <dt className="text-soft">Status</dt><dd>{human(r.acknowledgement_status)}, response {human(r.response_status).toLowerCase()}</dd>
        </dl>
        {r.location && (
          <MapContainer center={[r.location.lat, r.location.lon]} zoom={12} className="h-[150px] w-full" zoomControl={false} attributionControl={false}>
            <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
            <Marker position={[r.location.lat, r.location.lon]} icon={pinIcon} />
          </MapContainer>
        )}
      </div>
      {(r.message?.text || r.description) && <blockquote className="mt-2 whitespace-pre-line border-l-2 border-rule2 pl-2 text-[13px] text-soft">{r.message?.text || r.description}</blockquote>}
      <div className="mt-2 flex flex-wrap gap-1.5">
        <button className="btn" disabled={r.acknowledgement_status === 'ACKNOWLEDGED'} onClick={() => onAction(`/api/emergency/${r.id}/acknowledge`)}>Acknowledge</button>
        <button className="btn btn-sos" disabled={r.response_status !== 'NOT_STARTED'} onClick={() => onAction(`/api/emergency/${r.id}/dispatch`)}>Dispatch response</button>
        <Link className="btn" to="/risk-intelligence">View risk map</Link>
      </div>
      <p className="hint mt-1.5">{r.notice}</p>
    </div>
  )
}

export default function Incidents() {
  const { refresh } = usePlatform()
  const [tab, setTab] = useState('ACTIVE')
  const { data } = usePoll('/api/incidents', 2500)
  const [sel, setSel] = useState(null)
  const [replay, setReplay] = useState(false)
  const all = data?.incidents || []
  const rows = all.filter((i) => tab === 'ALL' || i.status === tab)
  useEffect(() => { if (!sel && rows.length) setSel(rows[0].id) }, [rows.length])
  const inc = all.find((i) => i.id === sel)

  const act = async (path, body) => { await api.post(path, body || {}); refresh() }
  const sosAction = (action, recipient) => act(`/api/sos/${inc.sos.id}/${action}`, { recipient, actor: recipient === 'police' ? 'Local police station' : recipient === 'ddma' ? 'District disaster management team' : 'Local residents' })

  if (!data) return <Loading />
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Incident command" note="Every emergency, detected or reported, becomes an incident. Recipients, calls and messages are simulated." />
      <div className="grid gap-4 xl:grid-cols-[320px_1fr]">
        <Sheet bodyClass="" title="Incidents">
          <Tabs value={tab} onChange={setTab} tabs={[{ key: 'ACTIVE', label: 'Active', count: all.filter((i) => i.status === 'ACTIVE').length },
            { key: 'RESOLVED', label: 'Resolved', count: all.filter((i) => i.status === 'RESOLVED').length }, { key: 'ALL', label: 'All', count: all.length }]} />
          <ul className="max-h-[70vh] divide-y divide-rule overflow-y-auto">
            {rows.length === 0 && <li className="p-3.5 text-soft">No incidents here. Start the demo or a sensor event to create one.</li>}
            {rows.map((i) => (
              <li key={i.id}>
                <button onClick={() => { setSel(i.id); setReplay(false) }} className={`w-full p-3 text-left ${sel === i.id ? 'bg-raise' : 'hover:bg-raise/50'}`} aria-current={sel === i.id}>
                  <div className="flex justify-between gap-2"><span className="num text-[13px] font-semibold">{i.id}</span><StateBadge state={i.current_state} size="sm" /></div>
                  <div className="text-[13px]">{i.name}, {i.state_name}</div>
                  <div className="hint">{i.priority}, {i.origin.replace('_', ' ').toLowerCase()}, opened {time(i.opened_at)}</div>
                </button>
              </li>
            ))}
          </ul>
        </Sheet>

        {inc ? (
          <div className="space-y-4">
            <header className={`border bg-deck p-4 ${inc.status === 'ACTIVE' && inc.current_state === 'EMERGENCY' ? 'border-2 border-emergency' : 'border-rule'}`}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="num text-[13px] text-mute">Incident {inc.id}</div>
                  <h2 className="font-cond text-[26px] font-bold leading-tight">{inc.name}</h2>
                  <div className="text-soft">{inc.district}, {inc.state_name}</div>
                </div>
                <div className="flex flex-col items-end gap-1.5">
                  <StateBadge state={inc.current_state} size="lg" />
                  <span className="tag">Priority {inc.priority}</span>
                </div>
              </div>
              <dl className="mt-3 grid gap-x-6 gap-y-1 text-[13px] sm:grid-cols-2">
                <div><dt className="lbl">Cause</dt><dd>{inc.cause}</dd></div>
                <div><dt className="lbl">Affected zone</dt><dd>{inc.exposure.boundary.kind}, ~{inc.exposure.boundary.area_km2} km² (prototype risk zone)</dd></div>
                <div><dt className="lbl">Exposure</dt><dd>{inc.exposure.population_in_reach ? `~${inc.exposure.population_in_reach.toLocaleString()} people` : 'No settlement inside the current zone'} (prototype estimate)</dd></div>
                <div><dt className="lbl">Opened</dt><dd className="num">{dateTime(inc.opened_at)}{inc.resolved_at ? `, resolved ${dateTime(inc.resolved_at)}` : ''}</dd></div>
              </dl>
              <div className="mt-3 flex flex-wrap gap-2">
                <Link className="btn" to={`/location/${inc.zone_id}`}>Location intelligence</Link>
                {inc.status === 'ACTIVE' && <button className="btn" onClick={() => act(`/api/incidents/${inc.id}/dispatch`)}>Dispatch response teams</button>}
                {inc.status === 'ACTIVE' && <button className="btn btn-go" onClick={() => act(`/api/incidents/${inc.id}/resolve`, { actor: 'District disaster management team', note: 'Area inspected' })}>Resolve incident</button>}
                <button className="btn" onClick={() => setReplay(!replay)}>{replay ? 'Hide replay' : '▶ Replay incident'}</button>
              </div>
            </header>

            {replay && <Sheet title="Incident replay"><Replay incidentId={inc.id} /></Sheet>}

            <Sheet title="Response status">
              <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {[['Residents', inc.response_status.residents], ['Police', inc.response_status.police], ['Disaster management', inc.response_status.disaster_management],
                  ['Response', inc.response_status.response], ['Incident', inc.response_status.incident]].map(([k, v]) => (
                  <div key={k}><dt className="lbl">{k}</dt><dd className="font-cond text-[16px] font-semibold">{v}</dd></div>
                ))}
              </dl>
              {inc.response_status.teams.length > 0 && (
                <ul className="mt-3 flex flex-wrap gap-1.5">{inc.response_status.teams.map((t) => <li key={t.id} className="tag">{t.name}: {human(t.status)}</li>)}</ul>
              )}
            </Sheet>

            {inc.sos && (
              <Sheet title={`SOS lifecycle — ${inc.sos.id}`} right={<span className="tag border-rain/40 text-rain">Simulated recipients</span>}>
                <SOSLifecycle sos={inc.sos} onAction={sosAction} />
                <details className="mt-2"><summary className="cursor-pointer text-[13px] text-soft">SOS message</summary>
                  <pre className="mt-1 whitespace-pre-wrap font-sans text-[12.5px] text-soft">{inc.sos.message}</pre></details>
              </Sheet>
            )}

            {inc.emergencies.length > 0 && (
              <Sheet title="People requesting help" bodyClass="space-y-3 p-3.5">
                {inc.emergencies.map((r) => <RequestView key={r.id} r={r} onAction={(p) => act(p)} />)}
              </Sheet>
            )}

            <div className="grid gap-4 lg:grid-cols-2">
              <Sheet title="Incident timeline"><Timeline items={inc.timeline} /></Sheet>
              <Sheet title="Prototype recommended response"><Recommended rec={inc.recommended} /></Sheet>
            </div>
          </div>
        ) : <p className="text-soft">Select an incident.</p>}
      </div>
    </div>
  )
}
