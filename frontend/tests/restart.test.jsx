// Restarting the demo must never produce a false "Backend not reachable",
// and the dashboard must keep serving data throughout.
import { beforeAll, expect, it } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'
import { PlatformProvider } from '../src/lib/platform'

beforeAll(() => {
  const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({})) })
  HTMLCanvasElement.prototype.getContext = () => ctx
  window.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
  window.scrollTo = () => {}
})

it('shows restart progress and never claims the backend is unreachable', async () => {
  render(<MemoryRouter initialEntries={['/demo']}><PlatformProvider><App /></PlatformProvider></MemoryRouter>)
  const btn = await screen.findByRole('button', { name: /Start demo/ }, { timeout: 8000 })
  fireEvent.click(btn)
  expect(await screen.findByText(/Restarting demo…/, {}, { timeout: 4000 })).toBeTruthy()

  const deadline = Date.now() + 25000
  let sawReady = false
  while (Date.now() < deadline) {
    expect(screen.queryByText(/Backend connection unavailable/)).toBeNull()
    expect(screen.queryByText(/Backend offline/)).toBeNull()
    if (screen.queryByText(/Normal conditions/)) { sawReady = true; break }
    await new Promise((r) => setTimeout(r, 400))
  }
  expect(sawReady).toBe(true)
  await waitFor(() => expect(screen.getAllByText(/Mangan Slope/).length).toBeGreaterThan(0), { timeout: 8000 })
  console.log('  ✓ restart completed with no false backend error')
}, 60000)
