// Drives the no-signal hero flow through the actual UI against the real backend.
import { beforeAll, expect, it } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'
import { PlatformProvider } from '../src/lib/platform'

const B = 'http://127.0.0.1:8000'
const post = (p, b = {}) => fetch(B + p, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) }).then((r) => r.json())

beforeAll(async () => {
  const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({})) })
  HTMLCanvasElement.prototype.getContext = () => ctx
  window.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
  window.scrollTo = () => {}
  let st = await post('/api/demo/start', { scenario: 'no_signal', zone_id: 'SK-02' })
  st = await post('/api/demo/next') // rapid escalation -> EMERGENCY
  expect(st.stages[1].state_after).toBe('EMERGENCY')
}, 30000)

it('emergency help: call fails with no signal, message fallback delivers with location', async () => {
  render(<MemoryRouter initialEntries={['/location/SK-02']}><PlatformProvider><App /></PlatformProvider></MemoryRouter>)
  fireEvent.click(await screen.findByRole('button', { name: /Call authority/ }, { timeout: 8000 }))
  fireEvent.click(screen.getByLabelText(/Simulate no network signal/))
  fireEvent.click(screen.getByRole('button', { name: /Start simulated call/ }))
  expect(await screen.findByText(/Call signal unavailable/, {}, { timeout: 9000 })).toBeTruthy()
  console.log('  ✓ call failed, fallback shown')
  const sendButtons = screen.getAllByRole('button', { name: /Send emergency message/ })
  fireEvent.click(sendButtons[sendButtons.length - 1])
  const box = screen.getByLabelText(/Emergency message/)
  expect(box.value).toMatch(/Mangan Slope, Sikkim/)
  fireEvent.change(box, { target: { value: box.value + '\nTwo people need help near the road bend.' } })
  fireEvent.click(screen.getByRole('button', { name: /^Send message$/ }))
  await waitFor(() => expect(screen.getAllByText(/Location attached ✓/).length).toBeGreaterThan(0), { timeout: 6000 })
  await waitFor(() => expect(screen.getByText(/Authority received — simulated ✓/)).toBeTruthy(), { timeout: 8000 })
  console.log('  ✓ message sent, location attached, delivery receipt')
  const reqs = await fetch(`${B}/api/emergency`).then((r) => r.json())
  const r = reqs.requests[0]
  expect(r.call_status).toBe('CALL_FAILED')
  expect(r.message.text).toMatch(/road bend/)
  expect(r.location.zone_code).toBe('SK-MAN-02')
  console.log('  ✓ backend record:', r.id, r.channel, r.call_status, r.message_status, r.location_status)
}, 45000)
