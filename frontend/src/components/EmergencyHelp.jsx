import { useEffect, useState } from 'react'
import { MapPin, MessageSquareWarning, PhoneCall, PhoneOff, Siren } from 'lucide-react'
import { api } from '../lib/api'
import { time, human } from '../lib/format'
import { StateBadge, Timeline } from './primitives'

const CALL_STEPS = ['CALL_INITIATED', 'CONNECTING', 'CONNECTED_SIMULATED', 'AUTHORITY_RECEIVED', 'RESPONSE_DISPATCHED']
const MSG_STEPS = [
  ['MESSAGE_COMPOSED', 'Message composed'], ['LOCATION_ATTACHED', 'Location attached'],
  ['MESSAGE_SENT', 'Message sent — simulated'], ['DELIVERED', 'Authority received — simulated'],
  ['MESSAGE_ACKNOWLEDGED', 'Acknowledged'], ['RESPONSE_INITIATED', 'Response initiated'], ['RESOLVED', 'Resolved'],
]
const CALL_LABEL = { CALL_INITIATED: 'Call initiated', CONNECTING: 'Connecting', CONNECTED_SIMULATED: 'Connected — simulated',
  AUTHORITY_RECEIVED: 'Authority received', RESPONSE_DISPATCHED: 'Response dispatched', CALL_FAILED: 'Call failed' }

const defaultText = (z) => `Emergency reported near ${z.name}, ${z.state_name}.\nPossible landslide incident.\nImmediate assistance required.\nPlease dispatch appropriate response support.`

function msgReached(req) {
  const done = new Set(['MESSAGE_COMPOSED'])
  if (req.location_status === 'LOCATION_ATTACHED') done.add('LOCATION_ATTACHED')
  const ms = req.message_status
  if (['MESSAGE_SENT', 'DELIVERED', 'MESSAGE_ACKNOWLEDGED'].includes(ms)) done.add('MESSAGE_SENT')
  if (['DELIVERED', 'MESSAGE_ACKNOWLEDGED'].includes(ms)) done.add('DELIVERED')
  if (req.acknowledgement_status === 'ACKNOWLEDGED') done.add('MESSAGE_ACKNOWLEDGED')
  if (['RESPONSE_INITIATED', 'RESPONSE_COMPLETED'].includes(req.response_status)) done.add('RESPONSE_INITIATED')
  if (req.resolution_status === 'RESOLVED') done.add('RESOLVED')
  return done
}

function Steps({ steps, reached, failedAt }) {
  return (
    <ol className="space-y-1">
      {steps.map(([k, l]) => (
        <li key={k} className={`flex items-center gap-2 text-[13px] ${reached.has(k) ? 'text-ink' : 'text-mute'}`}>
          <span className={`h-2.5 w-2.5 ${failedAt === k ? 'bg-evacuate' : reached.has(k) ? 'bg-stable' : 'border border-rule2'}`} />
          {l}{reached.has(k) ? ' ✓' : ''}
        </li>
      ))}
    </ol>
  )
}

function LocationBlock({ zone, risk, loc }) {
  return (
    <div className="border border-rule2 bg-night/60 p-2.5 text-[12.5px]">
      <div className="mb-1 flex items-center gap-1.5 font-medium text-stable"><MapPin className="h-3.5 w-3.5" />
        {loc ? 'Location attached ✓' : 'Location ready'}</div>
      <dl className="grid grid-cols-[86px_1fr] gap-x-2 gap-y-0.5">
        <dt className="text-mute">Place</dt><dd>{zone.name}, {zone.state_name}</dd>
        <dt className="text-mute">Coordinates</dt><dd className="num">{(loc?.lat ?? zone.lat).toFixed(4)}, {(loc?.lon ?? zone.lon).toFixed(4)}</dd>
        <dt className="text-mute">Zone</dt><dd className="num">{zone.code}</dd>
        {loc && <><dt className="text-mute">Landmark</dt><dd>{loc.nearest_landmark}</dd></>}
        <dt className="text-mute">Time</dt><dd className="num">{time(loc?.attached_at || new Date().toISOString())}</dd>
        <dt className="text-mute">Risk</dt><dd>{risk}</dd>
      </dl>
      <p className="mt-1.5 text-[11px] text-mute">Prototype zone coordinates. The system does not track any phone.</p>
    </div>
  )
}

export default function EmergencyHelp({ zone, risk, onChange, compact = false }) {
  const [opts, setOpts] = useState(null)
  const [view, setView] = useState('home')
  const [req, setReq] = useState(null)
  const [authority, setAuthority] = useState('Police / Local Emergency')
  const [noSignal, setNoSignal] = useState(false)
  const [text, setText] = useState('')
  const [attach, setAttach] = useState(true)
  const [report, setReport] = useState({ incident_type: 'Person trapped', severity: 'CRITICAL', description: '', reporter: 'Simulated resident' })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const emergency = risk === 'EMERGENCY'

  useEffect(() => { api.get('/api/emergency/options').then(setOpts).catch(() => {}) }, [])
  useEffect(() => { setText(defaultText(zone)) }, [zone.id])
  useEffect(() => {
    if (!req) return undefined
    const t = setInterval(async () => {
      try { setReq(await api.get(`/api/emergency/${req.id}`)) } catch { /* keep last */ }
    }, 1200)
    return () => clearInterval(t)
  }, [req?.id])

  const run = async (fn) => {
    setBusy(true); setErr(null)
    try { const r = await fn(); setReq(r); onChange?.() } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  const call = () => run(async () => { setView('calling'); return api.post('/api/emergency/call', { zone_id: zone.id, authority, no_signal: noSignal }) })
  const send = () => run(async () => { setView('messaging'); return api.post('/api/emergency/message', { zone_id: zone.id, text, attach_location: attach, request_id: req?.call ? req.id : undefined }) })
  const submitReport = () => run(async () => { setView('reported'); return api.post('/api/emergency/report', { zone_id: zone.id, ...report }) })
  const reset = () => { setReq(null); setView('home'); setText(defaultText(zone)) }

  const callFailed = req?.call_status === 'CALL_FAILED'

  return (
    <section aria-label="Get emergency help"
      className={`${emergency ? 'border-2 border-emergency bg-emergencybg/70' : 'border border-rule bg-deck'} p-4`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className={`font-cond font-bold ${emergency ? 'text-[22px] text-white' : 'text-[16px]'}`}>
            {emergency ? 'Get emergency help' : 'Report an emergency'}
          </h2>
          <p className="text-[13px] text-soft">
            {emergency ? 'Emergency assistance available.' : 'Anyone in a monitored zone can request help, even when no warning is active.'}
            {' '}All calls and messages here are simulated.
          </p>
        </div>
        <div className="text-right text-[12.5px]">
          <div>{zone.name}, {zone.state_name}</div>
          <div className="mt-0.5 flex items-center justify-end gap-2"><StateBadge state={risk} size="sm" /><span className="text-stable">Location sharing ready</span></div>
        </div>
      </div>
      {err && <p className="mt-2 text-[13px] text-evacuate" role="alert">{err}</p>}

      {view === 'home' && (
        <div className={`mt-3 grid gap-2 ${compact ? '' : 'sm:grid-cols-3'}`}>
          <button className="btn btn-sos py-3 text-[15px]" onClick={() => setView('call')}><PhoneCall className="h-5 w-5" />Call authority</button>
          <button className="btn btn-sos py-3 text-[15px]" onClick={() => setView('message')}><MessageSquareWarning className="h-5 w-5" />Send emergency message</button>
          <button className="btn btn-sos py-3 text-[15px]" onClick={() => setView('report')}><Siren className="h-5 w-5" />Report emergency</button>
        </div>
      )}

      {view === 'call' && (
        <div className="mt-3 space-y-3">
          <div className="grid gap-1.5 sm:grid-cols-2">
            {(opts?.authorities || [authority]).map((a) => (
              <label key={a} className={`flex cursor-pointer items-center gap-2 border px-3 py-2 text-[13px] ${authority === a ? 'border-rain bg-rain/10' : 'border-rule2'}`}>
                <input type="radio" name="auth" checked={authority === a} onChange={() => setAuthority(a)} className="accent-[#86CBE0]" />{a}
              </label>
            ))}
          </div>
          <label className="flex items-center gap-2 text-[13px]"><input type="checkbox" checked={noSignal} onChange={(e) => setNoSignal(e.target.checked)} />
            Simulate no network signal</label>
          <div className="flex gap-2"><button className="btn btn-sos" onClick={call} disabled={busy}><PhoneCall className="h-4 w-4" />Start simulated call</button>
            <button className="btn" onClick={reset}>Back</button></div>
        </div>
      )}

      {view === 'calling' && req && (
        <div className="mt-3 space-y-3">
          <div className="tag border-rain/40 text-rain">Simulated emergency call to {req.call?.authority}</div>
          {!callFailed ? (
            <Steps steps={CALL_STEPS.map((s) => [s, CALL_LABEL[s]])} reached={new Set(CALL_STEPS.slice(0, CALL_STEPS.indexOf(req.call_status) + 1))} />
          ) : (
            <div className="arrive border-2 border-watch bg-watch/10 p-3" role="alert">
              <div className="flex items-center gap-2 font-cond text-[17px] font-bold text-watch"><PhoneOff className="h-5 w-5" />Call signal unavailable</div>
              <p className="mt-1 text-[13px]">Your emergency call could not be connected. Use the message fallback to send your emergency request and location.</p>
              <button className="btn btn-sos mt-2 py-2.5 text-[15px]" onClick={() => setView('message')}><MessageSquareWarning className="h-5 w-5" />Send emergency message</button>
            </div>
          )}
          {!callFailed && <button className="btn" onClick={reset}>Close</button>}
        </div>
      )}

      {view === 'message' && (
        <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_260px]">
          <div>
            <label className="lbl" htmlFor="em-text">Emergency message (you can edit it)</label>
            <textarea id="em-text" className="field mt-1 h-32 resize-y" value={text} onChange={(e) => setText(e.target.value)} />
            <label className="mt-2 flex items-center gap-2 text-[13px]"><input type="checkbox" checked={attach} onChange={(e) => setAttach(e.target.checked)} />Attach location, zone ID, time and risk state</label>
            <div className="mt-2 flex gap-2"><button className="btn btn-sos" onClick={send} disabled={busy || !text.trim()}>Send message</button>
              <button className="btn" onClick={reset}>Back</button></div>
          </div>
          {attach && <LocationBlock zone={zone} risk={risk} />}
        </div>
      )}

      {view === 'messaging' && req && (
        <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_260px]">
          <div>
            <div className="mb-2 text-[13px]"><b>Emergency message</b> to {req.message?.recipient}. Status: <span className="font-semibold text-rain">{human(req.message_status)} — simulated</span></div>
            <Steps steps={MSG_STEPS} reached={msgReached(req)} />
            <button className="btn mt-3" onClick={reset}>New request</button>
          </div>
          {req.location && <LocationBlock zone={zone} risk={risk} loc={req.location} />}
        </div>
      )}

      {view === 'report' && (
        <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_260px]">
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="lbl">Emergency type
              <select className="field mt-1" value={report.incident_type} onChange={(e) => setReport({ ...report, incident_type: e.target.value })}>
                {(opts?.types || ['Person trapped']).map((t) => <option key={t}>{t}</option>)}
              </select></label>
            <label className="lbl">Severity
              <select className="field mt-1" value={report.severity} onChange={(e) => setReport({ ...report, severity: e.target.value })}>
                {(opts?.severities || ['CRITICAL']).map((t) => <option key={t}>{t}</option>)}
              </select></label>
            <label className="lbl sm:col-span-2">What is happening?
              <textarea className="field mt-1 h-20" value={report.description} onChange={(e) => setReport({ ...report, description: e.target.value })} placeholder="Two people trapped under debris near the road bend." /></label>
            <label className="lbl">Reporter
              <select className="field mt-1" value={report.reporter} onChange={(e) => setReport({ ...report, reporter: e.target.value })}>
                <option>Simulated resident</option><option>Simulated passer-by</option><option>Simulated field volunteer</option>
              </select></label>
            <div className="lbl">Photo or evidence
              <div className="field mt-1 text-mute">Attachment simulated in this prototype</div></div>
            <div className="flex gap-2 sm:col-span-2"><button className="btn btn-sos" onClick={submitReport} disabled={busy}>Submit report</button>
              <button className="btn" onClick={reset}>Back</button></div>
          </div>
          <div><LocationBlock zone={zone} risk={risk} /><p className="hint mt-1">Location source: simulated monitoring zone. To report elsewhere, open that zone's page.</p></div>
        </div>
      )}

      {view === 'reported' && req && (
        <div className="arrive mt-3 border border-emergency/60 bg-night/50 p-3 text-[13px]">
          <div className="font-cond text-[17px] font-bold text-emergency">New emergency report</div>
          <dl className="mt-1 grid grid-cols-[100px_1fr] gap-y-0.5">
            <dt className="text-mute">Incident</dt><dd className="num">{req.incident_id}</dd>
            <dt className="text-mute">Type</dt><dd>{req.incident_type}</dd>
            <dt className="text-mute">Severity</dt><dd>{req.severity}</dd>
            <dt className="text-mute">Received</dt><dd className="num">{time(req.timestamp)}</dd>
            <dt className="text-mute">Location</dt><dd>Attached ✓</dd>
            <dt className="text-mute">Status</dt><dd>{human(req.status)}</dd>
          </dl>
          <p className="hint mt-1">The command centre sees this report immediately.</p>
          <button className="btn mt-2" onClick={reset}>Done</button>
        </div>
      )}

      {req && view !== 'home' && (
        <details className="mt-3">
          <summary className="cursor-pointer text-[13px] text-soft">Communication timeline ({req.timeline.length})</summary>
          <div className="mt-2"><Timeline items={req.timeline.map((t) => ({ ...t, category: 'communication' }))} /></div>
        </details>
      )}
    </section>
  )
}
