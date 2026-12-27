// Renders every route against the real backend (must be running on :8000) and
// fails on runtime errors or React console errors. jsdom cannot judge visuals;
// this checks that each screen mounts and fills with real data.
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'
import { PlatformProvider } from '../src/lib/platform'

const B = 'http://127.0.0.1:8000'
const post = (p, b = {}) => fetch(B + p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) }).then((r) => r.json())
const errors = []

beforeAll(async () => {
  window.scrollTo = () => {}
  // jsdom has no canvas; give Leaflet's canvas renderer a no-op 2D context.
  const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({})), set: (t, k, v) => { t[k] = v; return true } })
  HTMLCanvasElement.prototype.getContext = () => ctx
  window.ResizeObserver = window.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} }
  window.matchMedia = window.matchMedia || (() => ({ matches: false, addListener() {}, removeListener() {} }))
  const orig = console.error
  vi.spyOn(console, 'error').mockImplementation((...a) => { const m = a.map(String).join(' '); if (!m.includes('Not implemented')) errors.push(m); })
  // Put the platform into a rich state: hero demo run to the emergency stages.
  let st = await post('/api/demo/start', { scenario: 'hero', zone_id: 'SK-02' })
  for (let i = 0; i < 8; i++) st = await post('/api/demo/next')
  await post('/api/emergency/report', { zone_id: 'MZ-01', incident_type: 'Road blocked', severity: 'HIGH' })
}, 30000)
afterEach(() => cleanup())

const ROUTES = [
  ['/command-centre', /Command centre/], ['/risk-intelligence', /Risk intelligence/], ['/monitoring', /Live readings|Sensor station/],
  ['/incidents', /INC-2026-SK-001/], ['/alerts', /Mangan Slope/], ['/public-warnings', /CRITICAL LANDSLIDE WARNING/],
  ['/response-operations', /All teams/], ['/scenario-lab', /Adjust conditions/], ['/regional-intelligence', /Risk escalation trend/],
  ['/ai-intelligence', /Confusion matrix/], ['/data-health', /Instrument status/], ['/location/SK-02', /Get emergency help/],
  ['/location/AS-05', /Why is this location still/], ['/demo', /Mangan Slope emergency/], ['/about', /What is simulated/], ['/map', /Risk intelligence/],
]

describe('every route renders with live data', () => {
  for (const [path, expected] of ROUTES) {
    it(path, async () => {
      const before = errors.length
      render(<MemoryRouter initialEntries={[path]}><PlatformProvider><App /></PlatformProvider></MemoryRouter>)
      const found = await screen.findAllByText(expected, {}, { timeout: 8000 })
      expect(found.length).toBeGreaterThan(0)
      await new Promise((r) => setTimeout(r, 1500)) // let polls land
      const mine = errors.slice(before)
      if (mine.length) console.log(path, 'ERRORS:\n' + mine.map((e) => e.slice(0, 300)).join('\n'))
      expect(mine).toEqual([])
    }, 20000)
  }
})
