import { ArrowDown, ArrowRight, ArrowUp } from 'lucide-react'
import { ago, n, time } from '../lib/format'
import { style } from '../lib/states'
import { Mark, Meter, Sparkline, StateBadge } from './primitives'

export function Confirmation({ a }) {
  const groups = a.fused.evidence_groups
  const confirmed = a.state === 'EMERGENCY'
  return (
    <div>
      <ul>
        {Object.entries(a.signals).map(([k, s]) => (
          <Mark key={k} ok={s.confirmed} warn={s.suppressed || !s.available} label={s.label}
            detail={s.suppressed ? 'Excluded — likely sensor anomaly' : !s.available ? 'Source unavailable' : `${Math.round(s.proximity)}% of site trigger`} />
        ))}
      </ul>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {Object.entries(groups).map(([g, v]) => (
          <span key={g} className={`tag ${v ? 'border-stable/60 text-stable' : ''}`}>{g}: {v ? 'confirmed' : 'not confirmed'}</span>
        ))}
      </div>
      <p className={`mt-2 font-cond text-[15px] font-bold ${confirmed ? 'text-emergency' : 'text-soft'}`}>
        {confirmed ? 'Confirmed escalation' : `Confirmed up to ${a.fused.confirmation_cap}`}
      </p>
      <p className="text-[12.5px] text-soft">{a.fused.confirmation_reason}</p>
      {a.fused.guard_note && <p className="mt-1.5 border-l-2 border-watch pl-2 text-[12.5px] text-watch">{a.fused.guard_note}</p>}
      <p className="hint mt-2">Independent evidence groups are counted, not individual signals. Prototype decision rule, not an official warning threshold.</p>
    </div>
  )
}

export function Thresholds({ a }) {
  const p = a.threshold_profile
  return (
    <div className="space-y-3">
      <Meter label="Rainfall trigger" value={a.thresholds.rainfall} detail={`Site trigger ${p.rainfall_24h} mm / 24 h or ${p.rainfall_7d} mm / 7 d`} />
      <Meter label="Wetness trigger" value={a.thresholds.wetness} detail={`Site trigger ${p.soil_moisture}% soil moisture`} />
      <Meter label="Deformation trigger" value={a.thresholds.deformation} detail={`Site trigger ${p.displacement_velocity} mm/h (simulated sensor)`} />
      <Meter label="Acceleration trigger" value={a.thresholds.acceleration} detail={`Site trigger ${p.displacement_acceleration} mm/h²`} />
      <div className="flex items-center gap-2 text-[13px]"><span className="text-soft">Combined trigger</span><StateBadge state={a.state} size="sm" /></div>
      <p className="hint">Thresholds are prototype site-specific profiles and are not operational government thresholds.</p>
    </div>
  )
}

export function Why({ a }) {
  const e = a.explanation
  return (
    <div className="space-y-3">
      <p className="text-[15px] leading-snug">{e.sentence}</p>
      <div className="space-y-2.5">
        {e.contributing_signals.map((c) => <Meter key={c.signal} label={c.signal} value={c.proximity} detail={c.detail} />)}
      </div>
      <div className="text-[13px]"><span className="text-soft">Historical landslide</span> <b className="font-cond">{e.historical_landslide}</b></div>
      {e.negative && (
        <div className="border-t border-rule pt-3">
          <h3 className="font-cond text-[15px] font-semibold">{e.negative.title}</h3>
          <ul className="mt-1">{e.negative.checklist.map((c) => <Mark key={c.signal} ok={c.confirmed} warn={c.suppressed} label={c.signal} />)}</ul>
          <p className="mt-1 text-[13px] text-soft">{e.negative.reason}</p>
        </div>
      )}
      <details>
        <summary className="cursor-pointer text-[13px] text-soft">Model-associated factors (Random Forest)</summary>
        <ul className="mt-1 text-[12.5px]">
          {e.model_factors.map((f) => (
            <li key={f.feature} className="flex justify-between border-b border-rule py-1"><span>{f.label}</span>
              <span className="num text-soft">{f.value} {f.unit} · weight {(f.importance * 100).toFixed(1)}%</span></li>
          ))}
        </ul>
      </details>
      <p className="hint">{e.wording_note}</p>
    </div>
  )
}

export function Confidence({ a }) {
  const c = a.confidence
  const q = { HIGH: 'text-stable', MODERATE: 'text-watch', LOW: 'text-evacuate' }[c.evidence_quality]
  return (
    <div>
      <div className="flex gap-6">
        <div><div className="lbl">Prototype model confidence</div><div className="num text-[28px] font-semibold">{c.value}%</div></div>
        <div><div className="lbl">Evidence quality</div><div className={`num text-[28px] font-semibold ${q}`}>{c.evidence_quality}</div></div>
      </div>
      <ul className="mt-2">
        {c.evidence.map((e) => <Mark key={e.source} ok={e.status === 'AVAILABLE'} warn={e.status !== 'AVAILABLE'} label={e.source}
          detail={e.status !== 'AVAILABLE' ? e.status.toLowerCase() : undefined} />)}
      </ul>
      {c.reasons.map((r) => <p key={r} className="mt-1 border-l-2 border-watch pl-2 text-[12.5px] text-watch">{r}</p>)}
      <p className="hint mt-2">{c.note}</p>
    </div>
  )
}

export function Agreement({ a, anomalies }) {
  const g = a.agreement
  const tone = { STRONG_AGREEMENT: 'text-stable', DISAGREEMENT: 'text-watch', PARTIAL: 'text-prepare', NO_ANOMALY: 'text-soft' }[g.verdict]
  return (
    <div>
      <ul className="grid grid-cols-2 gap-x-4">
        {g.sources.map((s) => (
          <li key={s.source} className="flex justify-between border-b border-rule py-1 text-[13px]">
            <span>{s.source}</span>
            <span className={`font-cond font-semibold ${s.status === 'HIGH' ? 'text-prepare' : s.status === 'UNAVAILABLE' ? 'text-evacuate' : 'text-soft'}`}>{s.status}</span>
          </li>
        ))}
      </ul>
      <p className={`mt-2 font-cond text-[15px] font-bold ${tone}`}>{g.label}</p>
      <p className="hint">Evidence agreement: {g.summary}</p>
      {(anomalies || a.anomalies.items).map((x, i) => (
        <div key={i} className="mt-2 border border-watch/50 bg-watch/5 p-2.5 text-[12.5px]">
          <div className="font-medium text-watch">{x.verdict === 'LIKELY_SENSOR_ANOMALY' ? 'Possible sensor anomaly' : x.verdict === 'LIKELY_ENVIRONMENTAL' ? 'Environmental anomaly more likely' : 'Uncertain anomaly'}</div>
          <div>{x.sensor}: <b>{String(x.value)}</b> (expected {x.expected_range})</div>
          <div className="mt-1 flex flex-wrap gap-1.5">{Object.entries(x.cross_checks).map(([k, v]) => <span key={k} className="tag">{k} {v ? '✓' : '✗'}</span>)}</div>
          <div className="mt-1 text-soft">{x.summary}</div>
        </div>
      ))}
    </div>
  )
}

export function Exposure({ zone, a }) {
  const imp = a.impact
  return (
    <div className="space-y-3">
      <ol className="space-y-0">
        {imp.chain.map((c, i) => (
          <li key={c.step}>
            <div className="border-l-2 pl-3" style={{ borderColor: i === 1 ? style(a.state).hex : '#34514E' }}>
              <div className="text-[11px] text-mute">{c.step.toLowerCase().replace(/^\w/, (x) => x.toUpperCase())}</div>
              <div className="text-[13.5px] font-medium">{c.name}</div>
              <div className="text-[12px] text-soft">{c.detail}</div>
            </div>
            {i < imp.chain.length - 1 && <ArrowDown className="my-0.5 ml-1 h-3.5 w-3.5 text-mute" aria-hidden="true" />}
          </li>
        ))}
      </ol>
      <dl className="grid grid-cols-[150px_1fr] gap-y-1 border-t border-rule pt-2 text-[13px]">
        <dt className="text-soft">Estimated affected area</dt><dd className="num">~{imp.boundary.area_km2} km², {imp.boundary.kind.toLowerCase()}</dd>
        <dt className="text-soft">People in reach</dt><dd className="num">{imp.population_in_reach ? `~${imp.population_in_reach.toLocaleString()}` : 'None within current zone'}</dd>
        <dt className="text-soft">Settlements</dt><dd>{zone.exposure.settlements.map((s) => `${s.name} (~${s.population_estimate.toLocaleString()}, ${s.distance_km} km)`).join('; ')}</dd>
        <dt className="text-soft">Roads</dt><dd>{zone.exposure.roads.join(', ')}</dd>
        <dt className="text-soft">Critical infrastructure</dt><dd>{zone.exposure.critical_infrastructure.join(', ')}</dd>
        <dt className="text-soft">Safe zones</dt><dd>{zone.exposure.safe_zones.map((s) => `${s.name}, ${s.distance_km} km`).join('; ')}</dd>
        <dt className="text-soft">Evacuation zone</dt><dd>{zone.exposure.evacuation_zone}</dd>
        <dt className="text-soft">Response route</dt><dd>{imp.response_route}</dd>
      </dl>
      <p className="hint">Prototype vulnerability estimate — not official population or infrastructure data. {imp.boundary.notice}</p>
    </div>
  )
}

export function Window({ a }) {
  const w = a.escalation_window
  return (
    <div>
      <div className="lbl">Potential escalation window</div>
      <div className={`num mt-0.5 text-xl font-semibold ${w.available ? 'text-prepare' : 'text-soft'}`}>{w.available ? w.label : '—'}</div>
      <p className="mt-1 text-[13px]">{w.message}</p>
      {w.basis && <p className="hint">{w.basis}</p>}
      <p className="hint mt-1">{w.notice}</p>
    </div>
  )
}

export function Memory({ memory }) {
  const ep = memory.current_episode
  if (!memory.transitions.length) return <p className="hint">No state transitions recorded. Transitions are recorded as they happen; nothing is back-filled.</p>
  return (
    <div>
      {memory.trajectory && <p className="font-cond text-[16px] font-semibold">{memory.trajectory}</p>}
      {memory.began && <p className="text-[13px] text-soft">{memory.began}</p>}
      <ol className="mt-2 space-y-2">
        {(ep.length ? ep : memory.transitions.slice(-6)).map((m, i) => (
          <li key={i} className="grid grid-cols-[60px_1fr] gap-2 text-[13px]">
            <span className="num text-mute">{time(m.at)}</span>
            <div>
              <div className="flex items-center gap-1.5"><StateBadge state={m.from} size="sm" /><ArrowRight className="h-3 w-3 text-mute" /><StateBadge state={m.to} size="sm" />
                <span className="num text-[11px] text-mute">confidence {m.confidence}%, {m.evidence_quality.toLowerCase()} evidence</span></div>
              <div className="mt-0.5 text-soft">{m.evidence.length ? m.evidence.join(', ') : 'No confirmed signal'}</div>
            </div>
          </li>
        ))}
      </ol>
    </div>
  )
}

const TREND_ROWS = [
  ['soil_moisture', 'Soil moisture', '%', '#86CBE0'],
  ['rainfall_24h', 'Rainfall 24 h', 'mm', '#6DB6D6'],
  ['displacement', 'Displacement', 'mm', '#B08AD8'],
  ['displacement_velocity', 'Velocity', 'mm/h', '#D49BF2'],
  ['crack_width', 'Crack width', 'mm', '#A9BDBA'],
]

export function Readings({ reading, trends = {}, station }) {
  const r = reading
  const accel = trends.movement?.status === 'ACCELERATING'
  const Arrow = ({ d }) => (d === 'UP' ? <ArrowUp className="inline h-3.5 w-3.5 text-prepare" aria-label="rising" /> : d === 'DOWN' ? <ArrowDown className="inline h-3.5 w-3.5 text-stable" aria-label="falling" /> : <ArrowRight className="inline h-3.5 w-3.5 text-mute" aria-label="steady" />)
  const cell = (label, value, unit) => (
    <div className="border-b border-rule py-1.5"><div className="lbl">{label}</div><div className="num text-[17px] font-semibold">{value}<span className="ml-0.5 text-[11px] font-normal text-mute">{unit}</span></div></div>
  )
  return (
    <div className="space-y-4">
      {accel && <p className="beat border border-emergency bg-emergencybg px-3 py-2 font-cond text-[15px] font-bold text-white" role="status">Ground movement accelerating</p>}
      <div>
        <h3 className="mb-1 text-[13px] font-medium text-soft">Rainfall</h3>
        <div className="grid grid-cols-3 gap-x-4 sm:grid-cols-5">
          {cell('1 h', n(r.rainfall_1h), 'mm')}{cell('6 h', n(r.rainfall_6h), 'mm')}{cell('24 h', n(r.rainfall_24h), 'mm')}
          {cell('7 d', n(r.rainfall_7d, 0), 'mm')}{cell('30 d', n(r.rainfall_30d, 0), 'mm')}{cell('90 d', n(r.rainfall_90d, 0), 'mm')}
          {cell('Intensity', n(r.rainfall_intensity), 'mm/h')}{cell('Anomaly', `×${n(r.rainfall_anomaly, 2)}`, '')}
          {cell('Gauge B 24 h', n(r.rain_gauge_b_24h), 'mm')}{cell('Forecast 24 h', n(r.forecast_24h), 'mm')}
        </div>
      </div>
      <div>
        <h3 className="mb-1 text-[13px] font-medium text-soft">Hydrological</h3>
        <div className="grid grid-cols-2 gap-x-4 sm:grid-cols-4">
          {cell('Soil moisture', n(r.soil_moisture), '%')}{cell('Saturation', n(r.saturation), '%')}
          {cell('Antecedent wetness', n(r.antecedent_wetness), '%')}{cell('Drainage', r.drainage, '')}
        </div>
      </div>
      <div>
        <h3 className="mb-1 text-[13px] font-medium text-soft">Ground movement <span className="tag ml-1 border-rain/40 text-rain">Simulated deformation sensor</span></h3>
        <div className="grid grid-cols-2 gap-x-4 sm:grid-cols-3">
          {cell('Displacement', n(r.displacement, 2), 'mm')}{cell('Velocity', n(r.displacement_velocity, 3), 'mm/h')}
          {cell('Acceleration', n(r.displacement_acceleration, 4), 'mm/h²')}{cell('Crack width', n(r.crack_width, 2), 'mm')}
          {cell('Tilt', n(r.tilt, 3), '°')}{cell('Vibration', n(r.vibration, 2), 'mm/s')}
        </div>
        <p className="mt-1 text-[13px]">Movement: <b className={`font-cond ${accel ? 'text-emergency' : ''}`}>{trends.movement?.status || 'STEADY'}</b></p>
      </div>
      {Object.keys(trends).length > 1 && (
        <div>
          <h3 className="mb-1 text-[13px] font-medium text-soft">Rate of change (last readings)</h3>
          <table className="w-full text-[13px]">
            <tbody>
              {TREND_ROWS.filter(([k]) => trends[k]).map(([k, l, u, c]) => {
                const t = trends[k]
                return (
                  <tr key={k} className="border-b border-rule">
                    <td className="py-1.5">{l}</td>
                    <td><Sparkline data={t.series} color={c} /></td>
                    <td className="num text-soft">{t.series.map((v) => n(v, k === 'displacement_velocity' ? 2 : 1)).join(' → ')}</td>
                    <td className="num whitespace-nowrap text-right"><Arrow d={t.direction} /> {t.change > 0 ? '+' : ''}{n(t.change, 2)} {u}<span className="text-mute"> ({t.per_hour > 0 ? '+' : ''}{n(t.per_hour, 2)}/h sim.)</span></td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="hint">Terrain: slope {r.slope}°, elevation {r.elevation} m, temperature {n(r.temperature)} °C. Last reading {ago(r.timestamp)}{station ? `, ${station.readings} readings from ${station.station_id}` : ''}.</p>
    </div>
  )
}

export function Recommended({ rec }) {
  return (
    <div>
      <ol className="list-decimal space-y-1 pl-5 text-[13.5px]">{rec.actions.map((x) => <li key={x}>{x}</li>)}</ol>
      <p className="hint mt-2">{rec.label}</p>
    </div>
  )
}
