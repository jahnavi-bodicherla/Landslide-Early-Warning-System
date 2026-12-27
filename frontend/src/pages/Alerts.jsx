import { useState } from 'react'
import { Link } from 'react-router-dom'
import { usePlatform, usePoll } from '../lib/platform'
import { api } from '../lib/api'
import { human, time } from '../lib/format'
import { Loading, PageHead, Sheet, StateBadge, Tabs } from '../components/primitives'

export default function Alerts() {
  const { refresh } = usePlatform()
  const [tab, setTab] = useState('ACTIVE')
  const { data, reload } = usePoll('/api/alerts', 3000)
  if (!data) return <Loading />
  const all = data.alerts
  const rows = all.filter((a) => tab === 'ALL' || a.status === tab)
  const act = async (id, verb) => { await api.post(`/api/alerts/${id}/${verb}`, { actor: 'Command centre operator' }); reload(); refresh() }
  const count = (s) => all.filter((a) => s === 'ALL' || a.status === s).length
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Alerts" note="An alert opens when a zone reaches PREPARE. It follows the zone until it is resolved." />
      <Sheet bodyClass="">
        <Tabs value={tab} onChange={setTab} tabs={['ALL', 'ACTIVE', 'ACKNOWLEDGED', 'RESOLVED'].map((k) => ({ key: k, label: human(k), count: count(k) }))} />
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] text-[13px]">
            <thead><tr className="border-b border-rule text-left text-mute">
              {['Location', 'Risk state', 'Trigger', 'Time', 'Confidence', 'Evidence', 'Public warning', 'SOS', 'Response', ''].map((h) => <th key={h} className="px-3 py-2 font-normal">{h}</th>)}
            </tr></thead>
            <tbody>
              {rows.length === 0 && <tr><td colSpan={10} className="p-4 text-soft">No alerts in this view.</td></tr>}
              {rows.map((a) => (
                <tr key={a.id} className="border-b border-rule align-top">
                  <td className="px-3 py-2"><div className="font-medium">{a.name}</div><div className="hint">{a.district}, {a.state_name}</div></td>
                  <td className="px-3 py-2"><StateBadge state={a.state} size="sm" /><div className="hint mt-1">peak {a.peak_state}</div></td>
                  <td className="max-w-[260px] px-3 py-2 text-soft">{a.confirmed_signals.join(', ') || a.trigger}</td>
                  <td className="num px-3 py-2">{time(a.created_at)}</td>
                  <td className="num px-3 py-2">{a.confidence}%</td>
                  <td className="px-3 py-2">{a.evidence_quality.toLowerCase()}</td>
                  <td className="px-3 py-2">{human(a.public_warning_status)}</td>
                  <td className="px-3 py-2">{human(a.sos_status)}</td>
                  <td className="px-3 py-2">{a.response_status}</td>
                  <td className="whitespace-nowrap px-3 py-2">
                    <div className="flex gap-1.5">
                      {a.incident_id ? <Link className="btn px-2 py-1" to="/incidents">View incident</Link> : <Link className="btn px-2 py-1" to={`/location/${a.zone_id}`}>View zone</Link>}
                      {a.status === 'ACTIVE' && <button className="btn px-2 py-1" onClick={() => act(a.id, 'acknowledge')}>Acknowledge</button>}
                      {a.status !== 'RESOLVED' && <button className="btn px-2 py-1" onClick={() => act(a.id, 'resolve')}>Resolve</button>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Sheet>
    </div>
  )
}
