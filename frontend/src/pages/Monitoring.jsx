import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Pause, Play, StepForward } from 'lucide-react'
import { usePlatform, usePoll } from '../lib/platform'
import { api } from '../lib/api'
import { ago, human, n, time } from '../lib/format'
import { PageHead, Sheet, Sim, StateBadge, Trend } from '../components/primitives'
import { Confirmation, Readings, Thresholds } from '../components/Intel'

const FAULTS = [
  ['soil_moisture', 'STUCK_HIGH', 'Soil probe stuck at 99%'],
  ['rain_gauge_b', 'DROPOUT', 'Rain gauge B under-reading'],
  ['extensometer', 'SPIKE', 'Extensometer spike'],
  ['extensometer', 'OFFLINE', 'Deformation sensor offline'],
]

export function ZonePicker({ value, onChange, id = 'zone-pick' }) {
  const { zones } = usePlatform()
  const sorted = [...zones].sort((a, b) => a.state_name.localeCompare(b.state_name) || a.name.localeCompare(b.name))
  return (
    <>
      <label htmlFor={id} className="sr-only">Monitoring zone</label>
      <select id={id} className="field w-auto max-w-xs" value={value} onChange={(e) => onChange(e.target.value)}>
        {sorted.map((z) => <option key={z.id} value={z.id}>{z.state_name} — {z.name} ({z.code})</option>)}
      </select>
    </>
  )
}

export default function Monitoring() {
  const { refresh } = usePlatform()
  const [zid, setZid] = useState('SK-02')
  const [mode, setMode] = useState('CRITICAL_COMBINED')
  const [interval, setIntervalS] = useState(5)
  const { data: stream, reload } = usePoll(`/api/sensor-stream/${zid}`, 1500)
  const { data: detail, reload: reloadDetail } = usePoll(`/api/monitoring-zones/${zid}`, 2000)
  const st = stream?.station
  const running = st?.status === 'CONNECTED_SIMULATED'
  const a = detail?.assessment

  const post = async (p, b) => { await api.post(p, b); reload(); reloadDetail(); refresh() }

  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Monitoring" note="Simulated sensor stations. No physical instrument is installed anywhere in this prototype.">
        <ZonePicker value={zid} onChange={setZid} />
        <Link className="btn" to={`/location/${zid}`}>Location intelligence</Link>
      </PageHead>

      <div className="grid gap-4 xl:grid-cols-[340px_1fr]">
        <div className="space-y-4">
          <Sheet title="Sensor station" right={<Sim />}>
            <dl className="grid grid-cols-[110px_1fr] gap-y-1 text-[13px]">
              <dt className="text-soft">Station</dt><dd className="num">{detail?.zone.station.id}</dd>
              <dt className="text-soft">Status</dt><dd className={running ? 'font-semibold text-rain' : ''}>{st ? st.status_label : 'Idle — not streaming'}</dd>
              <dt className="text-soft">Mode</dt><dd>{st ? st.mode_label : '—'}</dd>
              <dt className="text-soft">Readings</dt><dd className="num">{st?.readings ?? 0}</dd>
              <dt className="text-soft">Last update</dt><dd className="num">{st?.last_reading_at ? `${ago(st.last_reading_at)} (${time(st.last_reading_at)})` : '—'}</dd>
              <dt className="text-soft">Next reading</dt><dd className="num">{running && st.next_update_at ? time(st.next_update_at) : '—'}</dd>
            </dl>
            {st?.time_note && <p className="hint mt-2">{st.time_note}</p>}
          </Sheet>

          <Sheet title="Stream control">
            <fieldset>
              <legend className="lbl mb-1">Simulation mode</legend>
              {(stream?.modes || []).map((m) => (
                <label key={m.key} className={`mb-1 flex cursor-pointer gap-2 border px-2.5 py-1.5 text-[13px] ${mode === m.key ? 'border-rain bg-rain/10' : 'border-rule'}`}>
                  <input type="radio" name="mode" checked={mode === m.key} onChange={() => setMode(m.key)} className="mt-1 accent-[#86CBE0]" />
                  <span><span className="font-medium">{m.label}</span><span className="block text-[12px] text-soft">{m.description}</span></span>
                </label>
              ))}
            </fieldset>
            <label className="lbl mt-2 block">Reading every {interval} s
              <input type="range" min={3} max={30} value={interval} onChange={(e) => setIntervalS(+e.target.value)} className="mt-2 w-full" /></label>
            <div className="mt-3 flex flex-wrap gap-2">
              <button className="btn btn-go" onClick={() => post(`/api/sensor-stream/${zid}/start`, { mode, interval_seconds: interval })}><Play className="h-4 w-4" />{running ? 'Restart' : 'Start stream'}</button>
              <button className="btn" disabled={!running} onClick={() => post(`/api/sensor-stream/${zid}/stop`)}><Pause className="h-4 w-4" />Stop</button>
              <button className="btn" onClick={() => post(`/api/sensor-stream/${zid}/tick`)}><StepForward className="h-4 w-4" />One reading</button>
            </div>
          </Sheet>

          <Sheet title="Inject a sensor fault">
            <p className="mb-2 text-[12.5px] text-soft">Test the sensor anomaly engine and graceful degradation.</p>
            <div className="flex flex-wrap gap-1.5">
              {FAULTS.map(([inst, f, l]) => <button key={l} className="btn px-2 py-1 text-[12px]" onClick={() => post(`/api/sensor-stream/${zid}/fault`, { instrument: inst, fault: f })}>{l}</button>)}
              <button className="btn px-2 py-1 text-[12px]" onClick={async () => { for (const i of ['soil_moisture', 'rain_gauge_b', 'extensometer']) await api.post(`/api/sensor-stream/${zid}/fault`, { instrument: i, fault: 'CLEAR' }); reload(); reloadDetail() }}>Clear all faults</button>
            </div>
            {st && Object.keys(st.faults).length > 0 && <p className="mt-2 text-[12.5px] text-watch">Active: {Object.entries(st.faults).map(([k, v]) => `${human(k)} ${v.toLowerCase()}`).join(', ')}</p>}
          </Sheet>
        </div>

        <div className="space-y-4">
          {a && (
            <div className="sheet flex flex-wrap items-center gap-4 p-3.5">
              <StateBadge state={a.state} size="lg" />
              <Trend label={a.trend.label} direction={a.trend.direction} />
              <span className="text-[13px] text-soft">{detail.zone.name}, {detail.zone.state}</span>
              <span className="num ml-auto text-[13px] text-soft">confidence {a.confidence.value}%, {a.confidence.evidence_quality.toLowerCase()} evidence</span>
            </div>
          )}
          {stream && <Sheet title="Live readings" right={<Sim>Simulated sensor</Sim>}><Readings reading={stream.reading} trends={stream.trends} station={st} /></Sheet>}
          {st?.recent?.length > 0 && (
            <Sheet title="Last readings" bodyClass="overflow-x-auto">
              <table className="w-full min-w-[640px] text-[12.5px]">
                <thead><tr className="text-left text-mute">{['Time', 'Sim. h', '1 h mm', '24 h mm', 'Soil %', 'Disp. mm', 'Vel. mm/h', 'Accel.', 'State'].map((h) => <th key={h} className="px-3 py-1.5 font-normal">{h}</th>)}</tr></thead>
                <tbody className="num">
                  {[...st.recent].slice(-5).reverse().map((r, i) => (
                    <tr key={`${r.timestamp}-${r.simulated_hours}`} className={`border-t border-rule ${i === 0 ? 'arrive' : ''}`}>
                      <td className="px-3 py-1.5">{r.time}</td><td className="px-3">{r.simulated_hours}</td><td className="px-3">{n(r.rainfall_1h)}</td>
                      <td className="px-3">{n(r.rainfall_24h)}</td><td className="px-3">{n(r.soil_moisture)}</td><td className="px-3">{n(r.displacement, 2)}</td>
                      <td className="px-3">{n(r.displacement_velocity, 3)}</td><td className="px-3">{n(r.displacement_acceleration, 3)}</td>
                      <td className="px-3"><StateBadge state={r.state} size="sm" /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Sheet>
          )}
          {a && (
            <div className="grid gap-4 lg:grid-cols-2">
              <Sheet title="Confirmation status"><Confirmation a={a} /></Sheet>
              <Sheet title="Threshold status"><Thresholds a={a} /></Sheet>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
