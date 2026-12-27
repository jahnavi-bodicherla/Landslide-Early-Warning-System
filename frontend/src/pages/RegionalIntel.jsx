import { memo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { usePoll } from '../lib/platform'
import { STATES, style } from '../lib/states'
import { Figure, Loading, PageHead, Sheet, StateBadge, Tabs } from '../components/primitives'

const AX = { stroke: '#7E9794', fontSize: 11 }
const TT = { contentStyle: { background: '#142628', border: '1px solid #34514E', fontSize: 12 }, labelStyle: { color: '#E7F0EE' } }

const Trend = memo(function Trend({ data }) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data}>
        <CartesianGrid stroke="#28413F" vertical={false} />
        <XAxis dataKey="date" tick={AX} stroke="#34514E" minTickGap={16} />
        <YAxis tick={AX} stroke="#34514E" />
        <Tooltip {...TT} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {STATES.slice(1, 4).map((s) => <Bar key={s} dataKey={s.toLowerCase()} name={s} stackId="a" fill={style(s).hex} />)}
      </BarChart>
    </ResponsiveContainer>
  )
})

const RainVsWarnings = memo(function RainVsWarnings({ data }) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <ComposedChart data={data}>
        <CartesianGrid stroke="#28413F" vertical={false} />
        <XAxis dataKey="date" tick={AX} stroke="#34514E" minTickGap={16} />
        <YAxis yAxisId="l" tick={AX} stroke="#34514E" />
        <YAxis yAxisId="r" orientation="right" tick={AX} stroke="#34514E" />
        <Tooltip {...TT} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar yAxisId="l" dataKey="mean_rainfall_24h" name="Mean 24 h rainfall (mm)" fill="#3F86A6" />
        <Line yAxisId="r" dataKey="prepare_or_above" name="Zones at PREPARE+" stroke="#E8832B" dot={false} strokeWidth={2} />
        <Line yAxisId="r" dataKey="guard_activations" name="False-alarm guard activations" stroke="#D8B42A" dot={false} strokeDasharray="4 3" />
      </ComposedChart>
    </ResponsiveContainer>
  )
})

const HBars = memo(function HBars({ data, x, y, color = '#86CBE0', height = 220 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ left: 10 }}>
        <CartesianGrid stroke="#28413F" horizontal={false} />
        <XAxis type="number" tick={AX} stroke="#34514E" />
        <YAxis type="category" dataKey={y} tick={AX} stroke="#34514E" width={130} />
        <Tooltip {...TT} />
        <Bar dataKey={x} fill={color} />
      </BarChart>
    </ResponsiveContainer>
  )
})

export default function RegionalIntel() {
  const [w, setW] = useState('30')
  const { data } = usePoll(`/api/regional-intelligence?window=${w}`, 15000)
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="Regional intelligence" note={data?.label} />
      <Tabs value={w} onChange={setW} tabs={[{ key: '7', label: '7 days' }, { key: '30', label: '30 days' }, { key: '90', label: '90 days' }]} />
      {!data ? <Loading /> : (
        <div className="mt-4 space-y-4">
          <div className="sheet grid grid-cols-2 gap-4 p-4 md:grid-cols-4">
            <Figure label="Escalations" value={data.escalations} sub="Zone state increases" />
            <Figure label="False-alarm guard activations" value={data.guard_activations} sub="Escalations held back" tone="text-watch" />
            <Figure label="Session incidents" value={data.session.incidents} sub="Measured this session" />
            <Figure label="Mean acknowledgement" value={data.session.mean_ack_seconds !== null ? `${data.session.mean_ack_seconds}s` : '—'} sub={data.session.mean_response_seconds !== null ? `Mean dispatch ${data.session.mean_response_seconds}s` : 'No acknowledged incidents yet'} />
          </div>
          <Sheet title="Risk escalation trend" right={<span className="hint">{data.history_note}</span>}><Trend data={data.trend} /></Sheet>
          <div className="grid gap-4 lg:grid-cols-2">
            <Sheet title="Rainfall against warnings"><RainVsWarnings data={data.trend} /></Sheet>
            <Sheet title="Risk state distribution">
              <HBars data={data.state_distribution.filter((d) => d.zone_days)} x="zone_days" y="state" />
              <p className="hint">Zone-days in each state over the window.</p>
            </Sheet>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Sheet title="State-wise risk" bodyClass="overflow-x-auto">
              <table className="w-full text-[13px]">
                <thead><tr className="text-left text-mute"><th className="py-1 font-normal">State</th><th className="font-normal">Mean score</th><th className="font-normal">Warning days</th><th className="font-normal">Now</th></tr></thead>
                <tbody>{data.state_wise.map((s) => (
                  <tr key={s.state} className="border-t border-rule"><td className="py-1.5">{s.state}</td><td className="num">{s.average_score}</td><td className="num">{s.warning_days}</td>
                    <td className="flex flex-wrap gap-1 py-1.5">{STATES.filter((k) => s.current[k]).map((k) => <span key={k} className="num text-[12px]" style={{ color: style(k).hex }}>{k[0]}{s.current[k]}</span>)}</td></tr>
                ))}</tbody>
              </table>
              <p className="hint mt-1">Now: current zones by state (S stable, W watch, P prepare, E evacuate/emergency).</p>
            </Sheet>
            <Sheet title="Most frequently triggered signals"><HBars data={data.signal_frequency} x="zone_days" y="signal" color="#D8B42A" height={180} /></Sheet>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Sheet title="Top escalating locations" bodyClass="divide-y divide-rule">
              {data.top_escalating.map((z) => (
                <Link key={z.zone_id} to={`/location/${z.zone_id}`} className="flex items-center justify-between gap-2 px-3.5 py-2 text-[13px] hover:bg-raise">
                  <span>{z.name}<span className="hint ml-1">{z.state_name}</span></span>
                  <span className="flex items-center gap-2"><span className="num text-soft">{z.warning_days} warning days</span><StateBadge state={z.current_state} size="sm" /></span>
                </Link>
              ))}
            </Sheet>
            <Sheet title="Sensor health and SOS lifecycle">
              <HBars data={data.sensor_health} x="instruments" y="status" color="#35A266" height={130} />
              <div className="mt-2 text-[13px]"><div className="lbl mb-1">SOS by status (this session)</div>
                {data.session.sos_lifecycle.length ? data.session.sos_lifecycle.map((s) => <span key={s.status} className="tag mr-1.5">{s.status.toLowerCase()} {s.count}</span>) : <span className="text-soft">No SOS generated yet.</span>}
              </div>
              <p className="hint mt-2">{data.session.label}</p>
            </Sheet>
          </div>
        </div>
      )}
    </div>
  )
}
