// The Risk Map must mount a real Leaflet map with a measurable container and
// render markers from the live API — not a blank box.
import { beforeAll, expect, it } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'
import ZoneMap from '../src/components/ZoneMap'
import { PlatformProvider } from '../src/lib/platform'

beforeAll(() => {
  const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({})) })
  HTMLCanvasElement.prototype.getContext = () => ctx
  window.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
  window.scrollTo = () => {}
  // jsdom reports every element as 0x0; Leaflet then believes nothing is visible
  // and adds no markers. Give it a viewport-sized container.
  Object.defineProperty(HTMLElement.prototype, 'clientWidth', { configurable: true, get: () => 900 })
  Object.defineProperty(HTMLElement.prototype, 'clientHeight', { configurable: true, get: () => 600 })
  HTMLElement.prototype.getBoundingClientRect = () => ({ x: 0, y: 0, top: 0, left: 0, right: 900, bottom: 600, width: 900, height: 600 })
})

const zone = (id, lat, lon, extra = {}) => ({
  id, code: `${id}-X`, name: `Zone ${id}`, state_name: 'Sikkim', district: 'Mangan', lat, lon,
  state: 'STABLE', score: 20, trend: '→ Steady', susceptibility: 'HIGH', confirmed_signals: 0, confidence: 70,
  data_quality: 'ONLINE', sensor_live: false, station_id: `SIM-${id}`, rainfall_24h: 10, soil_moisture: 40,
  displacement_velocity: 0.1, has_incident: false, has_warning: false, historical_event: false,
  population_estimate: 100, last_update: new Date().toISOString(), overlay: null, ...extra,
})

it('mounts one map with a positioned, sized container', () => {
  const { container } = render(<ZoneMap zones={[zone('SK-02', 27.5, 88.5)]} className="h-[400px]" />)
  const maps = container.querySelectorAll('.leaflet-container')
  expect(maps.length).toBe(1)                                   // no duplicate initialisation
  const wrapper = container.firstChild
  expect(wrapper.style.position).toBe('relative')               // caller classes cannot flatten it
  expect(wrapper.style.minHeight).toBe('280px')
  expect(container.querySelector('.leaflet-tile-pane')).toBeTruthy()
  expect(container.querySelector('.leaflet-control-zoom')).toBeTruthy()  // zoom controls present
})

it('skips broken coordinates instead of crashing', () => {
  const zones = [zone('OK-1', 27.5, 88.5), zone('BAD-1', null, 88.5), zone('BAD-2', 999, 88.5), zone('BAD-3', 27.5, undefined)]
  const { container } = render(<ZoneMap zones={zones} />)
  expect(container.querySelectorAll('.leaflet-container').length).toBe(1)
  expect(container.querySelectorAll('.leaflet-marker-icon').length).toBeGreaterThan(0)
})

it('renders all 160 zones from the live backend on the risk map route', async () => {
  const { container } = render(
    <MemoryRouter initialEntries={['/risk-intelligence']}><PlatformProvider><App /></PlatformProvider></MemoryRouter>,
  )
  await screen.findAllByText(/Risk intelligence/, {}, { timeout: 8000 })
  await waitFor(() => expect(screen.getByText(/160 zones/)).toBeTruthy(), { timeout: 8000 })
  await waitFor(() => expect(container.querySelectorAll('.leaflet-marker-icon').length).toBeGreaterThan(5), { timeout: 8000 })
  expect(container.querySelectorAll('.leaflet-container').length).toBe(1)
  const pins = container.querySelectorAll('.zone-pin, .cluster-pin')
  expect(pins.length).toBeGreaterThan(5)
  console.log(`  ✓ ${container.querySelectorAll('.leaflet-marker-icon').length} map markers/clusters rendered`)
}, 30000)
