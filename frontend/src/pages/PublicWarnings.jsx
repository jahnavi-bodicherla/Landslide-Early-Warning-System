import { useState } from 'react'
import { Link } from 'react-router-dom'
import { usePoll } from '../lib/platform'
import { dateTime, human, time } from '../lib/format'
import Phone from '../components/Phone'
import ZoneMap from '../components/ZoneMap'
import { Loading, PageHead, Sheet, Timeline } from '../components/primitives'

export default function PublicWarnings() {
  const { data } = usePoll('/api/public-warnings', 3000)
  const [sel, setSel] = useState(null)
  if (!data) return <Loading />
  const w = data.warnings.find((x) => x.id === sel) || data.warnings[0]
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Public warnings" note={data.notice} />
      {!w ? (
        <Sheet><p className="text-soft">No public warning has been simulated. A warning is generated automatically when a zone reaches EMERGENCY.</p>
          <Link to="/demo" className="btn btn-go mt-3">Run the demonstration</Link></Sheet>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[260px_1fr]">
          <Sheet title="Issued" bodyClass="divide-y divide-rule">
            {data.warnings.map((x) => (
              <button key={x.id} onClick={() => setSel(x.id)} className={`block w-full p-3 text-left ${x.id === w.id ? 'bg-raise' : 'hover:bg-raise/50'}`}>
                <div className="num text-[13px] font-semibold">{x.id}</div><div className="text-[13px]">{x.area}</div><div className="hint">{time(x.issued_at)}</div>
              </button>
            ))}
          </Sheet>
          <div className="space-y-4">
            <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
              <section className="border-2 border-emergency bg-emergencybg/60 p-4" aria-label="Public safety alert">
                <div className="tag border-watch/60 text-watch">Geo-targeted simulated alert</div>
                <h2 className="mt-2 font-cond text-[26px] font-bold text-white">{w.headline}</h2>
                <p className="font-cond text-[18px] font-semibold">{w.area}</p>
                <p className="mt-2 max-w-xl text-[15px]">{w.message}</p>
                <dl className="mt-3 grid grid-cols-[120px_1fr] gap-y-1 text-[13px]">
                  <dt className="text-soft">Alert ID</dt><dd className="num">{w.id}</dd>
                  <dt className="text-soft">Issued</dt><dd className="num">{dateTime(w.issued_at)}</dd>
                  <dt className="text-soft">Area</dt><dd>{w.area_detail}</dd>
                  <dt className="text-soft">Severity</dt><dd>{w.severity}</dd>
                  <dt className="text-soft">Source</dt><dd>{w.source}</dd>
                  <dt className="text-soft">Delivery status</dt><dd>{human(w.delivery_status)}</dd>
                  <dt className="text-soft">Recipients</dt><dd>~{w.recipients_estimate.toLocaleString()} ({w.recipients_label.toLowerCase()})</dd>
                  <dt className="text-soft">Safe zones</dt><dd>{w.safe_zones.map((s) => s.name).join('; ')}</dd>
                </dl>
                <p className="mt-3 text-[12px] text-soft">{w.notice}</p>
              </section>
              <Phone warning={w} />
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <Sheet title="Alert dissemination"><Timeline items={w.dissemination.map((d) => ({ ...d, category: 'warning' }))} /></Sheet>
              <Sheet title="Warning area" bodyClass=""><ZoneMap zones={[]} className="h-[300px]" extraPolygon={w.polygon} extraState="EMERGENCY"
                focus={{ lat: w.polygon[0][0], lon: w.polygon[0][1], zoom: 12 }} /></Sheet>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
