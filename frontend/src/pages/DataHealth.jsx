import { useState } from 'react'
import { usePlatform, usePoll } from '../lib/platform'
import { ago, human } from '../lib/format'
import { Loading, PageHead, Sheet, StateBadge } from '../components/primitives'
import { Agreement } from '../components/Intel'
import { ZonePicker } from './Monitoring'

const TONE = { ONLINE: 'text-stable', READY: 'text-stable', CONNECTED: 'text-stable', HEALTHY: 'text-stable', RUNNING: 'text-stable',
  DELAYED: 'text-watch', FALLBACK: 'text-watch', IDLE: 'text-soft', EXTERNAL: 'text-soft', SIMULATED: 'text-rain', DEGRADED: 'text-watch', OFFLINE: 'text-evacuate' }

export default function DataHealth() {
  const { zones } = usePlatform()
  const [zid, setZid] = useState('SK-02')
  const { data: sys } = usePoll('/api/system-health', 5000)
  const { data: dh } = usePoll(`/api/data-health/${zid}`, 2500)
  const { data: det } = usePoll(`/api/monitoring-zones/${zid}`, 2500)
  const degraded = zones.filter((z) => z.data_quality !== 'ONLINE')
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Data health" note="System components, simulated instrument status and the sensor anomaly engine." />
      <Sheet title="System health" className="mb-4">
        {!sys ? <Loading /> : (
          <ul className="grid gap-x-6 gap-y-2 sm:grid-cols-2 lg:grid-cols-3">
            {sys.components.map((c) => (
              <li key={c.name} className="flex items-start justify-between gap-3 border-b border-rule pb-1.5 text-[13px]">
                <span><span className="font-medium">{c.name}</span><span className="block text-[12px] text-mute">{c.detail}</span></span>
                <span className={`font-cond font-bold ${TONE[c.status] || ''}`}>{c.status}</span>
              </li>
            ))}
          </ul>
        )}
        {sys?.components.some((c) => c.status === 'FALLBACK') && <p className="mt-2 text-[12.5px] text-watch">Degraded mode: a component is using its fallback. The platform keeps running with in-memory storage or the fallback rule.</p>}
      </Sheet>
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <div className="space-y-4">
          <Sheet title="Instrument status" right={<ZonePicker value={zid} onChange={setZid} id="dh-zone" />} bodyClass="overflow-x-auto">
            {!dh ? <Loading /> : (
              <table className="w-full min-w-[560px] text-[13px]">
                <thead><tr className="text-left text-mute">{['Instrument', 'Status', 'Last reading', 'Missing (24 h)', 'Reliability'].map((h) => <th key={h} className="px-3 py-1.5 font-normal">{h}</th>)}</tr></thead>
                <tbody>{dh.instruments.map((i) => (
                  <tr key={i.instrument} className="border-t border-rule"><td className="px-3 py-1.5">{i.label}</td>
                    <td className={`px-3 font-cond font-bold ${TONE[i.status]}`}>{i.status}{i.stale ? ' (stale)' : ''}</td>
                    <td className="num px-3">{ago(i.last_reading)}</td><td className="num px-3">{i.missing_last_24h}</td><td className="px-3">{human(i.reliability)}</td></tr>
                ))}</tbody>
              </table>
            )}
            {dh?.confidence_reasons.map((r) => <p key={r} className="px-3 pb-2 text-[12.5px] text-watch">{r}</p>)}
            <p className="hint px-3 pb-3">{dh?.notice} Inject faults from the Monitoring page to test graceful degradation.</p>
          </Sheet>
          {det && <Sheet title="Sensor anomaly engine and cross-validation"><Agreement a={det.assessment} /></Sheet>}
        </div>
        <Sheet title="Stations with degraded data" bodyClass="divide-y divide-rule">
          {degraded.length === 0 && <p className="p-3.5 text-soft">All simulated stations online.</p>}
          {degraded.map((z) => (
            <button key={z.id} onClick={() => setZid(z.id)} className="flex w-full items-center justify-between gap-2 px-3.5 py-2 text-left text-[13px] hover:bg-raise">
              <span>{z.name}<span className="hint block">{z.station_id}, {z.state_name}</span></span>
              <span className="flex items-center gap-2"><span className={`font-cond font-bold ${TONE[z.data_quality]}`}>{z.data_quality}</span><StateBadge state={z.state} size="sm" /></span>
            </button>
          ))}
        </Sheet>
      </div>
    </div>
  )
}
