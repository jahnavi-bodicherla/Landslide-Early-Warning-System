import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePlatform, usePoll } from '../lib/platform'
import { api } from '../lib/api'
import { RANK, STATES, style } from '../lib/states'
import { time } from '../lib/format'
import ZoneMap from '../components/ZoneMap'
import { Figure, Sheet, StateBadge, Trend } from '../components/primitives'

function Distribution({ counts, total }) {
  return (
    <div>
      <div className="flex h-3 w-full" role="img" aria-label={STATES.map((s) => `${s} ${counts[s]}`).join(', ')}>
        {STATES.map((s) => counts[s] > 0 && <div key={s} style={{ width: `${(counts[s] / total) * 100}%`, background: style(s).hex }} />)}
      </div>
      <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1">
        {STATES.map((s) => (
          <span key={s} className="flex items-center gap-1.5 font-cond text-[13px]">
            <span className="h-2.5 w-2.5" style={{ background: style(s).hex }} />{s}<b className="num">{counts[s]}</b>
          </span>
        ))}
      </div>
    </div>
  )
}

export default function CommandCentre() {
  const { summary, zones, refresh } = usePlatform()
  const nav = useNavigate()
  const { data: alerts } = usePoll('/api/alerts?status=ALL', 3000)
  const { data: incidents } = usePoll('/api/incidents?status=ACTIVE', 3000)
  const { data: requests, reload: reloadReq } = usePoll('/api/emergency', 2500)
  const [selected, setSelected] = useState(null)

  const priority = useMemo(() => {
    const open = (alerts?.alerts || []).filter((a) => a.status !== 'RESOLVED')
    return open.sort((a, b) => RANK[b.state] - RANK[a.state] || b.score - a.score).slice(0, 6)
  }, [alerts])
  const openReq = (requests?.requests || []).filter((r) => r.resolution_status !== 'RESOLVED').slice(0, 4)
  const emergencyZones = zones.filter((z) => z.state === 'EMERGENCY')
  const sel = zones.find((z) => z.id === selected)

  const act = async (path) => { await api.post(path, {}); reloadReq(); refresh() }

  return (
    <div className="p-4 lg:p-5">
      {emergencyZones.length > 0 && (
        <div className="mb-4 flex flex-wrap items-center gap-3 border-2 border-emergency bg-emergencybg px-4 py-2.5" role="alert">
          <StateBadge state="EMERGENCY" />
          <span className="font-cond text-[17px] font-bold text-white">
            {emergencyZones.map((z) => `${z.name}, ${z.state_name}`).join('; ')}
          </span>
          <button className="btn btn-sos ml-auto" onClick={() => nav(`/location/${emergencyZones[0].id}`)}>Open emergency</button>
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-cond text-[26px] font-bold leading-tight">Command centre</h1>
          <p className="text-[13px] text-soft">Simulated prototype monitoring across all eight North Eastern states.</p>
        </div>
        <Link to="/demo" className="btn btn-go">Run the demonstration</Link>
      </div>

      <section aria-label="System status" className="sheet mb-4 grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-6">
        <Figure big label="Monitoring zones" value={summary?.zones ?? '—'} sub={`${summary?.states_covered ?? '—'} states, simulated`} />
        <Figure big label="Active sensor streams" value={summary?.active_sensor_streams ?? '—'} sub="Simulated stations" />
        <Figure big label="Warnings" value={summary?.warnings ?? '—'} sub="Zones at PREPARE or EVACUATE" tone={summary?.warnings ? 'text-prepare' : ''} />
        <Figure big label="Emergency incidents" value={summary?.active_incidents ?? '—'} sub={`${summary?.open_emergency_requests ?? 0} open help requests`} tone={summary?.active_incidents ? 'text-emergency' : ''} />
        <Figure big label="System health" value={summary ? `${summary.system_health}%` : '—'} sub="Simulated instruments online" tone="text-stable" />
        <div className="col-span-2 sm:col-span-3 lg:col-span-1 lg:hidden" />
        <div className="col-span-2 sm:col-span-3 lg:col-span-6">{summary && <Distribution counts={summary.state_counts} total={summary.zones} />}</div>
      </section>

      <div className="grid gap-4 xl:grid-cols-[1fr_380px]">
        <Sheet title="Regional risk overview" bodyClass="" right={<span className="hint">Click a cluster to expand it. Click a zone for its summary.</span>}>
          <ZoneMap zones={zones} selectedId={selected} onSelect={setSelected} overlays={['evacuation', 'warnings', 'incidents', 'stations']} className="h-[460px] lg:h-[560px]" />
          {sel && (
            <div className="flex flex-wrap items-center gap-3 border-t border-rule px-3.5 py-2.5">
              <StateBadge state={sel.state} />
              <div className="min-w-0">
                <div className="font-medium">{sel.name}</div>
                <div className="hint">{sel.district}, {sel.state_name} — {sel.code}, susceptibility {sel.susceptibility.toLowerCase()}</div>
              </div>
              <Trend label={sel.trend} direction={sel.trend.includes('↑') ? 'ESCALATING' : ''} />
              <Link className="btn btn-go ml-auto" to={`/location/${sel.id}`}>Open location intelligence</Link>
            </div>
          )}
        </Sheet>

        <div className="space-y-4">
          {openReq.length > 0 && (
            <Sheet title="New emergency reports" right={<span className="tag border-emergency/60 text-emergency">{openReq.length} open</span>} bodyClass="divide-y divide-rule">
              {openReq.map((r) => (
                <div key={r.id} className="arrive p-3 text-[13px]">
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-medium text-emergency">🔴 {r.incident_type}</div>
                    <span className="num text-mute">{time(r.timestamp)}</span>
                  </div>
                  <div>{r.zone_name}, {r.state}</div>
                  <div className="hint">Severity {r.severity.toLowerCase()}, via {r.channel.replace(/_/g, ' ').toLowerCase()}, location {r.location_status === 'LOCATION_ATTACHED' ? 'available ✓' : 'not attached'}, risk {r.risk_state}</div>
                  <div className="hint">Call {r.call_status ? r.call_status.replace(/_/g, ' ').toLowerCase() : '—'}, message {r.message_status ? r.message_status.replace(/_/g, ' ').toLowerCase() : '—'}, {r.acknowledgement_status.toLowerCase()}</div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Link className="btn" to={`/location/${r.location_id}`}>View location</Link>
                    <button className="btn" disabled={r.acknowledgement_status === 'ACKNOWLEDGED'} onClick={() => act(`/api/emergency/${r.id}/acknowledge`)}>Acknowledge</button>
                    <button className="btn btn-sos" disabled={r.response_status !== 'NOT_STARTED'} onClick={() => act(`/api/emergency/${r.id}/dispatch`)}>Dispatch response</button>
                  </div>
                </div>
              ))}
            </Sheet>
          )}

          <Sheet title="Priority incidents" bodyClass="divide-y divide-rule" right={<span className="hint">{incidents?.count ?? 0} active incidents</span>}>
            {priority.length === 0 && <p className="p-3.5 text-soft">No zone above WATCH. Routine monitoring.</p>}
            {priority.map((a) => (
              <div key={a.id} className="p-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0"><div className="truncate font-medium">{a.name}</div><div className="hint">{a.district}, {a.state_name}</div></div>
                  <StateBadge state={a.state} />
                </div>
                <ul className="mt-1.5 text-[12.5px] text-soft">
                  {a.confirmed_signals.map((s) => <li key={s}>{s}</li>)}
                </ul>
                <div className="mt-2 flex gap-1.5">
                  {a.incident_id && <Link className="btn btn-sos" to="/incidents">View incident</Link>}
                  <Link className="btn" to={`/location/${a.zone_id}`}>Location intelligence</Link>
                </div>
              </div>
            ))}
          </Sheet>
          <p className="hint">All zones, readings and incidents are prototype data.</p>
        </div>
      </div>
    </div>
  )
}
