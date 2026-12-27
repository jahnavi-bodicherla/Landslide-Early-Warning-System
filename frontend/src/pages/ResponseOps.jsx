import { useMemo, useState } from 'react'
import { usePoll } from '../lib/platform'
import { human, time } from '../lib/format'
import { Figure, Loading, PageHead, Sheet } from '../components/primitives'

const STATUSES = ['AVAILABLE', 'DISPATCHED', 'RESPONDING', 'ON_SCENE', 'COMPLETED']
const TONE = { AVAILABLE: 'text-soft', DISPATCHED: 'text-rain', RESPONDING: 'text-watch', ON_SCENE: 'text-stable', COMPLETED: 'text-mute' }
const TYPES = ['Police', 'Disaster Management', 'Medical', 'Search & Rescue', 'Local Administration']

export default function ResponseOps() {
  const { data } = usePoll('/api/response-teams', 2500)
  const [state, setState] = useState('')
  const teams = data?.teams || []
  const shown = useMemo(() => teams.filter((t) => !state || t.state === state), [teams, state])
  const assigned = shown.filter((t) => t.incident_id)
  if (!data) return <Loading />
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Response operations" note="Simulated response teams. Dispatched teams move to responding and on scene on a timer.">
        <select className="field w-auto" value={state} onChange={(e) => setState(e.target.value)} aria-label="Filter by state">
          <option value="">All states</option>{[...new Set(teams.map((t) => t.state))].map((s) => <option key={s}>{s}</option>)}
        </select>
      </PageHead>
      <div className="sheet mb-4 grid grid-cols-2 gap-4 p-4 sm:grid-cols-5">
        {STATUSES.map((s) => <Figure key={s} label={human(s)} value={shown.filter((t) => t.status === s).length} tone={TONE[s]} />)}
      </div>
      {assigned.length > 0 && (
        <Sheet title="Assigned to incidents" className="mb-4" bodyClass="overflow-x-auto">
          <table className="w-full min-w-[620px] text-[13px]">
            <thead><tr className="text-left text-mute">{['Team', 'Type', 'Incident', 'Status', 'Updated'].map((h) => <th key={h} className="px-3 py-1.5 font-normal">{h}</th>)}</tr></thead>
            <tbody>{assigned.map((t) => (
              <tr key={t.id} className="border-t border-rule"><td className="px-3 py-1.5">{t.name}</td><td className="px-3">{t.type}</td>
                <td className="num px-3">{t.incident_id}</td><td className={`px-3 font-cond font-semibold ${TONE[t.status]}`}>{human(t.status)}</td><td className="num px-3">{time(t.updated_at)}</td></tr>
            ))}</tbody>
          </table>
        </Sheet>
      )}
      <Sheet title="All teams" bodyClass="overflow-x-auto">
        <table className="w-full min-w-[700px] text-[13px]">
          <thead><tr className="text-left text-mute"><th className="px-3 py-1.5 font-normal">State</th>{TYPES.map((t) => <th key={t} className="px-3 font-normal">{t}</th>)}</tr></thead>
          <tbody>
            {[...new Set(shown.map((t) => t.state))].map((s) => (
              <tr key={s} className="border-t border-rule">
                <td className="px-3 py-1.5">{s}</td>
                {TYPES.map((ty) => (
                  <td key={ty} className="px-3">
                    {shown.filter((t) => t.state === s && t.type === ty).map((t) => (
                      <span key={t.id} className={`mr-2 font-cond font-semibold ${TONE[t.status]}`} title={t.name}>{human(t.status)}</span>
                    ))}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="hint px-3 py-2">{data.label}</p>
      </Sheet>
    </div>
  )
}
