import { useState } from 'react'
import { api } from '../lib/api'
import { Ladder, PageHead, Sheet, StateBadge } from '../components/primitives'
import { Recommended, Why } from '../components/Intel'
import { ZonePicker } from './Monitoring'

const SLIDERS = [
  ['rainfall_pct', 'Rainfall', -80, 300, '%'],
  ['soil_moisture_pct', 'Soil moisture', -50, 80, '%'],
  ['deformation_pct', 'Deformation (velocity)', -80, 400, '%'],
  ['acceleration_pct', 'Displacement acceleration', -100, 300, '% of site trigger'],
  ['temperature_delta', 'Temperature', -10, 10, '°C'],
]
const PRESETS = [
  ['Spec example', { rainfall_pct: 40, soil_moisture_pct: 15, deformation_pct: 20, acceleration_pct: 20, temperature_delta: 0 }],
  ['Monsoon burst', { rainfall_pct: 160, soil_moisture_pct: 35, deformation_pct: 0, acceleration_pct: 0, temperature_delta: -2 }],
  ['Movement only', { rainfall_pct: 0, soil_moisture_pct: 0, deformation_pct: 300, acceleration_pct: 150, temperature_delta: 0 }],
  ['Worst case', { rainfall_pct: 200, soil_moisture_pct: 50, deformation_pct: 250, acceleration_pct: 150, temperature_delta: 0 }],
]
const ZERO = Object.fromEntries(SLIDERS.map(([k]) => [k, 0]))

export default function ScenarioLab() {
  const [zid, setZid] = useState('SK-02')
  const [adj, setAdj] = useState(ZERO)
  const [res, setRes] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const run = async (values = adj) => {
    setBusy(true); setErr(null)
    try { setRes(await api.post('/api/scenario/run', { zone_id: zid, ...values })) } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Scenario lab" note="Prototype scenario simulation. Adjust current conditions and see what the engines conclude. Nothing is stored or sent.">
        <ZonePicker value={zid} onChange={(v) => { setZid(v); setRes(null) }} />
      </PageHead>
      <div className="grid gap-4 xl:grid-cols-[360px_1fr]">
        <Sheet title="Adjust conditions">
          <div className="mb-3 flex flex-wrap gap-1.5">
            {PRESETS.map(([l, v]) => <button key={l} className="btn px-2 py-1 text-[12px]" onClick={() => { setAdj(v); run(v) }}>{l}</button>)}
          </div>
          <div className="space-y-4">
            {SLIDERS.map(([k, l, min, max, u]) => (
              <label key={k} className="block">
                <span className="flex justify-between text-[13px]"><span>{l}</span><span className="num font-semibold">{adj[k] > 0 ? '+' : ''}{adj[k]} {u}</span></span>
                <input type="range" min={min} max={max} value={adj[k]} onChange={(e) => setAdj({ ...adj, [k]: +e.target.value })} className="mt-2 w-full" />
              </label>
            ))}
          </div>
          <div className="mt-4 flex gap-2">
            <button className="btn btn-go" onClick={() => run()} disabled={busy}>{busy ? 'Running…' : 'Run scenario'}</button>
            <button className="btn" onClick={() => { setAdj(ZERO); setRes(null) }}>Reset</button>
          </div>
          {err && <p className="mt-2 text-[13px] text-evacuate" role="alert">{err}</p>}
        </Sheet>

        {!res ? (
          <Sheet><p className="text-soft">Choose a preset or move the sliders, then run the scenario.</p></Sheet>
        ) : (
          <div className="space-y-4">
            <div className="sheet grid gap-4 p-4 md:grid-cols-2">
              <div><div className="lbl">Current</div><StateBadge state={res.before.state} size="lg" /><div className="mt-2"><Ladder state={res.before.state} /></div></div>
              <div><div className="lbl">Scenario predicts</div><StateBadge state={res.after.state} size="lg" /><div className="mt-2"><Ladder state={res.after.state} /></div></div>
              <p className="text-[12px] text-mute md:col-span-2">{res.label} {res.assumptions.join(' ')}</p>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <Sheet title="What changed?">
                <table className="w-full text-[13px]">
                  <thead><tr className="text-left text-mute"><th className="py-1 font-normal">Signal</th><th className="font-normal">Before</th><th className="font-normal">Scenario</th></tr></thead>
                  <tbody className="num">{res.what_changed.map((c) => (
                    <tr key={c.signal} className="border-t border-rule"><td className="py-1.5 font-sans">{c.signal}</td><td>{Math.round(c.before)}%</td>
                      <td className={c.after > c.before ? 'text-prepare' : ''}>{Math.round(c.after)}%</td></tr>
                  ))}</tbody>
                </table>
                <p className="hint mt-2">Values are proximity to the zone's prototype site triggers.</p>
                <div className="mt-3 flex flex-wrap gap-1.5">{Object.entries(res.after.evidence_groups).map(([g, v]) => <span key={g} className={`tag ${v ? 'border-stable/60 text-stable' : ''}`}>{g} {v ? '✓' : '✗'}</span>)}</div>
                {res.after.guard && <p className="mt-2 border-l-2 border-watch pl-2 text-[12.5px] text-watch">{res.after.guard}</p>}
              </Sheet>
              <Sheet title="Recommended response"><Recommended rec={res.recommended} /></Sheet>
            </div>
            <Sheet title="Why the scenario reaches this state"><Why a={{ explanation: res.after.explanation }} /></Sheet>
          </div>
        )}
      </div>
    </div>
  )
}
