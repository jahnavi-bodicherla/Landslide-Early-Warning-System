import { memo } from 'react'
import { AlertTriangle, Check, Minus, X } from 'lucide-react'
import { RANK, STATES, style } from '../lib/states'
import { time } from '../lib/format'

export function StateBadge({ state, size = 'md', className = '' }) {
  const s = style(state)
  const sz = size === 'sm' ? 'px-1.5 py-px text-[11px]' : size === 'lg' ? 'px-3 py-1 text-base' : 'px-2 py-0.5 text-xs'
  return (
    <span
      className={`inline-flex items-center rounded-sm font-cond font-bold tracking-wide ${sz} ${state === 'EMERGENCY' ? 'beat' : ''} ${className}`}
      style={{ background: s.hex, color: s.ink }}
    >
      {state}
    </span>
  )
}

// The signature element: the five-step severity ladder. The current rung is
// solid; rungs the zone passed through in this episode carry a tick.
export function Ladder({ state, passed = [], compact = false }) {
  const cur = RANK[state] ?? 0
  return (
    <ol className={`flex ${compact ? 'gap-0.5' : 'gap-1'}`} aria-label={`Risk state ${state}`}>
      {STATES.map((s, i) => {
        const st = style(s)
        const on = i === cur
        const below = i < cur
        const visited = passed.includes(s)
        return (
          <li key={s} className="min-w-0 flex-1">
            <div
              className={`h-2 ${on && s === 'EMERGENCY' ? 'beat' : ''}`}
              style={{ background: on ? st.hex : below ? `${st.hex}66` : '#28413F' }}
            />
            {!compact && (
              <div className={`mt-1 truncate font-cond text-[11px] font-semibold ${on ? '' : 'text-mute'}`} style={on ? { color: st.hex } : undefined}>
                {s}{visited && !on ? ' ✓' : ''}
              </div>
            )}
          </li>
        )
      })}
    </ol>
  )
}

export function Trend({ label, direction }) {
  const c = direction?.startsWith('ESCALATING') ? 'text-evacuate' : direction === 'EASING' ? 'text-stable' : 'text-soft'
  return <span className={`font-cond font-semibold ${c}`}>{label}</span>
}

// Threshold proximity. The marker at 100% is the site trigger.
export function Meter({ label, value, detail, hex }) {
  const v = Math.max(0, value || 0)
  const width = Math.min(v, 150) / 1.5
  const color = hex || (v >= 100 ? '#E2453B' : v >= 85 ? '#E8832B' : v >= 70 ? '#D8B42A' : '#35A266')
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[13px] text-soft">{label}</span>
        <span className="num text-sm font-semibold" style={{ color }}>{Math.round(v)}%</span>
      </div>
      <div className="relative mt-1 h-1.5 bg-rule">
        <div className="h-full" style={{ width: `${width}%`, background: color }} />
        <div className="absolute inset-y-[-3px] w-px bg-ink/60" style={{ left: '66.67%' }} title="Site trigger (100%)" />
      </div>
      {detail && <div className="mt-1 text-[11px] text-mute">{detail}</div>}
    </div>
  )
}

export const Sparkline = memo(function Sparkline({ data = [], color = '#86CBE0', height = 26, width = 96 }) {
  const vals = data.filter((d) => d !== null && d !== undefined)
  if (vals.length < 2) return <span className="hint">building…</span>
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  const span = max - min || 1
  const pts = vals.map((v, i) => `${(i / (vals.length - 1)) * width},${height - 2 - ((v - min) / span) * (height - 4)}`).join(' ')
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <polyline points={pts} fill="none" stroke={color} strokeWidth="1.6" />
    </svg>
  )
})

export function Sheet({ title, right, children, className = '', bodyClass = 'p-3.5', id }) {
  return (
    <section className={`sheet ${className}`} aria-labelledby={id}>
      {(title || right) && (
        <header className="sheet-head">
          <h2 id={id} className="sheet-title">{title}</h2>
          {right}
        </header>
      )}
      <div className={bodyClass}>{children}</div>
    </section>
  )
}

export function Figure({ label, value, sub, tone, big }) {
  return (
    <div className="min-w-0">
      <div className="lbl">{label}</div>
      <div className={`num ${big ? 'text-[30px]' : 'text-2xl'} font-semibold leading-tight ${tone || 'text-ink'}`}>{value}</div>
      {sub && <div className="hint truncate">{sub}</div>}
    </div>
  )
}

export function Mark({ ok, warn, label, detail }) {
  const Icon = warn ? AlertTriangle : ok === null ? Minus : ok ? Check : X
  const c = warn ? 'text-watch' : ok === null ? 'text-mute' : ok ? 'text-stable' : 'text-mute'
  return (
    <li className="flex items-start gap-2 py-1">
      <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${c}`} aria-hidden="true" />
      <span className="min-w-0">
        <span className={ok ? 'text-ink' : 'text-soft'}>{label}</span>
        <span className="sr-only">{warn ? ' (warning)' : ok ? ' (yes)' : ' (no)'}</span>
        {detail && <span className="block text-[11px] text-mute">{detail}</span>}
      </span>
    </li>
  )
}

export function Timeline({ items = [], empty = 'Nothing recorded yet.', newest = false }) {
  if (!items.length) return <p className="hint">{empty}</p>
  const rows = newest ? [...items].reverse() : items
  const tone = { state: '#D8B42A', warning: '#FF3347', sos: '#E8832B', response: '#35A266', resolution: '#35A266',
    communication: '#86CBE0', report: '#FF3347', incident: '#E7F0EE' }
  return (
    <ol className="relative ml-1.5 border-l border-rule2">
      {rows.map((t, i) => (
        <li key={`${t.at}-${i}`} className="arrive relative pb-2.5 pl-4">
          <span className="absolute -left-[5px] top-1.5 h-2 w-2" style={{ background: tone[t.category] || '#7E9794' }} />
          <div className="num text-[12px] text-mute">{time(t.at)}</div>
          <div className="text-[13px] leading-snug">{t.event}</div>
        </li>
      ))}
    </ol>
  )
}

export function Sim({ children = 'Simulated' }) {
  return <span className="tag border-rain/40 text-rain">{children}</span>
}

export function Loading({ label = 'Loading' }) {
  return <p className="p-6 text-soft" role="status">{label}…</p>
}

export function ErrorNote({ message, onRetry }) {
  return (
    <div className="m-4 border border-evacuate/60 bg-evacuate/10 p-4 text-sm" role="alert">
      <p className="font-medium text-ink">{message}</p>
      {onRetry && <button className="btn mt-3" onClick={onRetry}>Retry</button>}
    </div>
  )
}

export function PageHead({ title, children, note }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="font-cond text-[26px] font-bold leading-tight">{title}</h1>
        {note && <p className="mt-0.5 max-w-3xl text-[13px] text-soft">{note}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  )
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div role="tablist" className="flex flex-wrap border-b border-rule">
      {tabs.map((t) => (
        <button key={t.key} role="tab" aria-selected={value === t.key} onClick={() => onChange(t.key)}
          className={`-mb-px border-b-2 px-3 py-2 text-[13px] font-medium ${value === t.key ? 'border-rain text-ink' : 'border-transparent text-soft hover:text-ink'}`}>
          {t.label}{t.count !== undefined && <span className="num ml-1.5 text-mute">{t.count}</span>}
        </button>
      ))}
    </div>
  )
}
