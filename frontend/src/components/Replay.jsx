import { useEffect, useMemo, useState } from 'react'
import { Pause, Play, RotateCcw } from 'lucide-react'
import { usePoll } from '../lib/platform'
import { time } from '../lib/format'
import { Ladder, StateBadge } from './primitives'
import ZoneMap from './ZoneMap'

export default function Replay({ incidentId }) {
  const { data } = usePoll(incidentId ? `/api/incidents/${incidentId}/replay` : null, 0)
  const frames = data?.frames || []
  const [i, setI] = useState(0)
  const [playing, setPlaying] = useState(false)

  useEffect(() => { setI(0); setPlaying(false) }, [incidentId])
  useEffect(() => {
    if (!playing) return undefined
    const t = setInterval(() => setI((x) => { if (x >= frames.length - 1) { setPlaying(false); return x } return x + 1 }), 650)
    return () => clearInterval(t)
  }, [playing, frames.length])

  const f = frames[i]
  const events = useMemo(() => frames.slice(0, i + 1).filter((x) => x.event).slice(-8).reverse(), [frames, i])
  const passed = useMemo(() => [...new Set(frames.slice(0, i + 1).map((x) => x.state))], [frames, i])
  if (!data) return <p className="hint">Loading replay…</p>
  if (!frames.length) return <p className="hint">No frames recorded for this incident.</p>

  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="tag border-rain/40 text-rain">Simulated incident replay</span>
        <button className="btn" onClick={() => setPlaying(!playing)} aria-label={playing ? 'Pause replay' : 'Play replay'}>
          {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}{playing ? 'Pause' : 'Play'}</button>
        <button className="btn" onClick={() => { setI(0); setPlaying(false) }}><RotateCcw className="h-4 w-4" />Reset</button>
        <span className="num text-[13px] text-soft">Frame {i + 1} / {frames.length}, {time(f.at)}</span>
      </div>
      <input type="range" min={0} max={frames.length - 1} value={i} onChange={(e) => { setI(+e.target.value); setPlaying(false) }}
        className="w-full" aria-label="Scrub the incident timeline" />
      <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_300px]">
        <ZoneMap zones={[]} className="h-[300px]" extraPolygon={f.polygon} extraState={f.state}
          focus={{ lat: data.lat, lon: data.lon, zoom: 12 }} />
        <div className="space-y-3">
          <div className="flex items-center gap-2"><StateBadge state={f.state} size="lg" /><span className="num text-soft">score {f.score}</span></div>
          <Ladder state={f.state} passed={passed} />
          <div className="text-[13px] text-soft">Risk zone ~{f.area_km2} km² (prototype estimate)</div>
          <ol className="space-y-1 text-[13px]">
            {events.map((e, k) => <li key={k} className={k === 0 ? 'arrive text-ink' : 'text-soft'}><span className="num text-mute">{time(e.at)}</span> {e.event}</li>)}
          </ol>
        </div>
      </div>
    </div>
  )
}
