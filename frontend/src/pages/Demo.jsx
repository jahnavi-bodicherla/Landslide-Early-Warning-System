import { Fragment, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Pause, Play, RotateCcw, SkipForward, X } from 'lucide-react'
import { usePlatform, usePoll } from '../lib/platform'
import { api } from '../lib/api'
import { human, time } from '../lib/format'
import ZoneMap from '../components/ZoneMap'
import Phone from '../components/Phone'
import Replay from '../components/Replay'
import { Ladder, PageHead, Sheet, StateBadge, Timeline, Trend } from '../components/primitives'
import { Confirmation } from '../components/Intel'
import { ZonePicker } from './Monitoring'

export default function Demo() {
  const { zones, refresh } = usePlatform()
  const { data: st, reload } = usePoll('/api/demo/status', 1500)
  const [scenario, setScenario] = useState('hero')
  const [zid, setZid] = useState('SK-02')
  const [busy, setBusy] = useState(false)
  const [restartStep, setRestartStep] = useState(null)
  const [phoneOpen, setPhoneOpen] = useState(false)
  const [seenWarning, setSeenWarning] = useState(null)
  const active = st?.active
  const zoneId = active ? st.zone_id : zid
  const { data: det } = usePoll(active ? `/api/monitoring-zones/${zoneId}` : null, 1500)

  const warning = det?.warning
  useEffect(() => {
    if (warning && warning.id !== seenWarning) { setSeenWarning(warning.id); setPhoneOpen(true) }
  }, [warning?.id])

  const call = async (path, body) => {
    setBusy(true)
    try { await api.post(path, body); await reload(); refresh() } finally { setBusy(false) }
  }

  // Rebuilding takes a few seconds. Show what is happening instead of letting
  // the UI look broken or, worse, claim the backend is unreachable.
  const RESTART_STEPS = ['Restarting demo…', 'Synchronizing monitoring zones…', 'Restoring sensor simulation…', 'Ready']
  const restart = async (path, body) => {
    setSeenWarning(null)
    setBusy(true)
    setRestartStep(0)
    const tick = setInterval(() => setRestartStep((n) => (n === null || n >= 2 ? n : n + 1)), 2200)
    try {
      await api.post(path, body)
      setRestartStep(3)
      await reload()
      refresh()
    } finally {
      clearInterval(tick)
      setBusy(false)
      setTimeout(() => setRestartStep(null), 900)
    }
  }
  const start = () => restart('/api/demo/start', { scenario, zone_id: zid, auto: false, interval_seconds: 7 })
  const done = active && st.index >= st.stages.length - 1
  const a = det?.assessment
  const req = det?.emergencies?.[0]
  const incident = det?.incident
  const passed = det?.memory.current_episode.map((m) => m.to) || []

  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Demo mode" note="Every state shown is computed by the engines from the stage inputs. Communication is simulated.">
        <select className="field w-auto" value={scenario} onChange={(e) => setScenario(e.target.value)} aria-label="Scenario" disabled={busy}>
          <option value="hero">Full lifecycle (hero)</option>
          <option value="no_signal">No-signal emergency</option>
        </select>
        <ZonePicker value={zid} onChange={setZid} id="demo-zone" />
        <button className="btn btn-go" onClick={start} disabled={busy}><Play className="h-4 w-4" />{active ? 'Restart demo' : 'Start demo'}</button>
        <button className="btn" onClick={() => call('/api/demo/next')} disabled={!active || done || busy}><SkipForward className="h-4 w-4" />Next stage</button>
        <button className="btn" onClick={() => call('/api/demo/auto', { auto: !st.auto, interval_seconds: 7 })} disabled={!active || done}>
          {st?.auto ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}{st?.auto ? 'Pause auto' : 'Auto-play'}</button>
        <button className="btn" onClick={() => restart('/api/demo/reset')} disabled={busy}><RotateCcw className="h-4 w-4" />Reset demo</button>
      </PageHead>

      {restartStep !== null && (
        <div className="mb-4 border border-rain/50 bg-rain/10 p-3" role="status" aria-live="polite">
          <div className="font-cond text-[16px] font-semibold text-rain">{RESTART_STEPS[restartStep]}</div>
          <ol className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[12.5px]">
            {RESTART_STEPS.map((t, i) => (
              <li key={t} className={i <= restartStep ? 'text-ink' : 'text-mute'}>{i < restartStep ? '✓ ' : ''}{t}</li>
            ))}
          </ol>
          <p className="hint mt-1">The previous state keeps serving the dashboard until the new one is ready.</p>
        </div>
      )}
      {!active ? (
        <Sheet>
          <p className="max-w-2xl text-[15px]">The hero demonstration takes Mangan Slope, Sikkim from normal conditions through rainfall, saturation and accelerating ground movement to a confirmed emergency, then runs the public warning, SOS, a resident's failed call with message fallback, acknowledgement, response and resolution.</p>
          <p className="mt-2 text-soft">Choose any zone to run the same scenario elsewhere. Starting a demo resets the platform to its opening state.</p>
        </Sheet>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[300px_1fr]">
          <Sheet title={st.title} bodyClass="p-0">
            <ol>
              {st.stages.map((s, i) => (
                <li key={s.key} className={`border-b border-rule px-3.5 py-2 ${i === st.index ? 'bg-raise' : ''}`} aria-current={i === st.index ? 'step' : undefined}>
                  <div className="flex items-center justify-between gap-2">
                    <span className={`text-[13px] ${s.done ? 'text-ink' : 'text-mute'} ${i === st.index ? 'font-semibold' : ''}`}>{i + 1}. {s.title}</span>
                    {s.state_after && <StateBadge state={s.state_after} size="sm" />}
                  </div>
                  {i === st.index && <p className="arrive mt-0.5 text-[12px] text-soft">{s.caption}</p>}
                </li>
              ))}
            </ol>
            {st.auto && <p className="hint px-3.5 py-2">Auto-play: next stage every {st.interval} s.</p>}
          </Sheet>

          <div className="space-y-4">
            {a && (
              <div className={`border bg-deck p-4 ${a.state === 'EMERGENCY' ? 'border-2 border-emergency' : 'border-rule'}`}>
                <div className="flex flex-wrap items-center gap-4">
                  <div><div className="font-cond text-[22px] font-bold">{det.zone.name}</div><div className="hint">{det.zone.district}, {det.zone.state}, {det.zone.code}</div></div>
                  <StateBadge state={a.state} size="lg" className="!text-[22px]" />
                  <Trend label={a.trend.label} direction={a.trend.direction} />
                  {det.memory.began && <span className="text-[13px] text-soft">{det.memory.began}</span>}
                  <Link to={`/location/${zoneId}`} className="btn ml-auto">Open location page</Link>
                </div>
                <div className="mt-3"><Ladder state={a.state} passed={passed} /></div>
                <p className="arrive mt-3 text-[15px]" key={a.explanation.sentence}>{a.explanation.sentence}</p>
              </div>
            )}

            <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
              <Sheet title="Dynamic risk zone" bodyClass="" right={a && <span className="hint">{a.impact.boundary.kind}, ~{a.impact.boundary.area_km2} km² (prototype estimate)</span>}>
                <ZoneMap zones={zones.filter((z) => z.id === zoneId)} className="h-[340px]" extraPolygon={a?.impact.boundary.polygon} extraState={a?.state}
                  overlays={['safe', 'settlements', 'warnings', 'stations', 'teams']} focus={det ? { lat: det.zone.lat, lon: det.zone.lon, zoom: 12 } : null} />
              </Sheet>
              {a && <Sheet title="Confirmation status"><Confirmation a={a} /></Sheet>}
            </div>

            <div className="grid gap-4 lg:grid-cols-3">
              <Sheet title="Alert dissemination">
                {warning ? <Timeline items={warning.dissemination.map((d) => ({ ...d, category: 'warning' }))} />
                  : <p className="hint">A public warning is generated when the zone reaches EMERGENCY.</p>}
                {warning && <button className="btn mt-2" onClick={() => setPhoneOpen(true)}>Show phone notification</button>}
              </Sheet>
              <Sheet title="Resident help request">
                {!req ? <p className="hint">No resident request yet.</p> : (
                  <dl className="grid grid-cols-[92px_1fr] gap-y-1 text-[13px]">
                    <dt className="text-soft">Call</dt><dd className={req.call_status === 'CALL_FAILED' ? 'font-semibold text-watch' : ''}>{req.call_status ? `${human(req.call_status)}${req.call?.failure_reason ? ' — no signal' : ''}` : '—'}</dd>
                    <dt className="text-soft">Fallback</dt><dd>{req.message ? 'Emergency message sent' : req.call?.fallback_offered ? 'Message fallback offered' : '—'}</dd>
                    <dt className="text-soft">Message</dt><dd>{req.message_status ? `${human(req.message_status)} — simulated` : '—'}</dd>
                    <dt className="text-soft">Location</dt><dd>{req.location_status === 'LOCATION_ATTACHED' ? `Attached ✓ ${req.zone_code}` : human(req.location_status)}</dd>
                    <dt className="text-soft">Acknowledged</dt><dd>{human(req.acknowledgement_status)}</dd>
                    <dt className="text-soft">Response</dt><dd>{human(req.response_status)}</dd>
                    <dt className="text-soft">Resolution</dt><dd>{human(req.resolution_status)}</dd>
                  </dl>
                )}
              </Sheet>
              <Sheet title="Response status">
                {!incident ? <p className="hint">No incident yet.</p> : (
                  <dl className="grid grid-cols-[130px_1fr] gap-y-1 text-[13px]">
                    <dt className="text-soft">Incident</dt><dd className="num">{incident.id}</dd>
                    {Object.entries({ Residents: incident.response_status.residents, Police: incident.response_status.police,
                      'Disaster management': incident.response_status.disaster_management, Response: incident.response_status.response,
                      Status: incident.response_status.incident }).map(([k, v]) => <Fragment key={k}><dt className="text-soft">{k}</dt><dd className="font-cond font-semibold">{v}</dd></Fragment>)}
                  </dl>
                )}
              </Sheet>
            </div>

            {incident && (
              <Sheet title={`Incident timeline — ${incident.id}`} right={<span className="hint">{incident.timeline.length} events</span>}>
                <div className="max-h-[360px] overflow-y-auto"><Timeline items={incident.timeline} newest /></div>
              </Sheet>
            )}
            {done && incident && <Sheet title="Replay the incident"><Replay incidentId={incident.id} /></Sheet>}
          </div>
        </div>
      )}

      {phoneOpen && warning && (
        <div className="fixed bottom-4 right-4 z-[1800] arrive" role="dialog" aria-label="Simulated phone notification">
          <div className="border border-rule bg-deck p-3">
            <div className="mb-2 flex items-center justify-between"><span className="text-[13px] font-medium">Simulated resident phone, {time(warning.issued_at)}</span>
              <button className="btn px-1.5 py-0.5" onClick={() => setPhoneOpen(false)} aria-label="Close phone notification"><X className="h-4 w-4" /></button></div>
            <Phone warning={warning} />
          </div>
        </div>
      )}
    </div>
  )
}
