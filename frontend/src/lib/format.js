const IST = { timeZone: 'Asia/Kolkata' }
export const time = (iso) => (iso ? new Date(iso).toLocaleTimeString('en-GB', { ...IST, hour12: false }) : '—')
export const hm = (iso) => (iso ? new Date(iso).toLocaleTimeString('en-GB', { ...IST, hour: '2-digit', minute: '2-digit' }) : '—')
export const dateTime = (iso) => (iso ? new Date(iso).toLocaleString('en-GB', { ...IST, day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false }) : '—')
export function ago(iso) {
  if (!iso) return '—'
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  if (s < 60) return `${s}s ago`
  if (s < 3600) return `${Math.round(s / 60)} min ago`
  return `${Math.round(s / 3600)} h ago`
}
export const n = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v) ? '—' : Number(v).toFixed(d))
export const pct = (v) => (v === null || v === undefined ? '—' : `${Math.round(v)}%`)
export const human = (s) => (s || '').replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase())
