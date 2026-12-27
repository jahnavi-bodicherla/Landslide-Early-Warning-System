const BASE = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')

// Not every failure means the backend is gone. A restart rebuilds state in a
// few seconds; during that window a request may be refused or slow, and the
// right answer is to retry quietly, not to declare the backend dead.
export const KIND = {
  OFFLINE: 'OFFLINE',       // nothing answered — process down or wrong port
  STARTING: 'STARTING',     // 503: platform is rebuilding
  MISSING: 'MISSING',       // 404
  CONFLICT: 'CONFLICT',     // 409
  SERVER: 'SERVER',         // 500/502/504
  INVALID: 'INVALID',       // 422
}
const MESSAGE = {
  OFFLINE: `Backend connection unavailable at ${BASE}. Start it with: uvicorn app.main:app --reload`,
  STARTING: 'Synchronizing demo…',
  MISSING: 'Requested monitoring zone is temporarily unavailable',
  CONFLICT: 'That action does not apply in the current state',
  SERVER: 'Server error — retrying…',
  INVALID: 'Some values were outside the accepted range',
}

export class ApiError extends Error {
  constructor(kind, message, status) {
    super(message || MESSAGE[kind])
    this.kind = kind
    this.status = status
    // Worth retrying: the backend may simply be mid-restart.
    this.transient = kind === KIND.OFFLINE || kind === KIND.STARTING || kind === KIND.SERVER
  }
}

const kindFor = (status) => (status === 503 ? KIND.STARTING : status === 404 ? KIND.MISSING
  : status === 409 ? KIND.CONFLICT : status === 422 ? KIND.INVALID
  : status >= 500 ? KIND.SERVER : KIND.SERVER)

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const BACKOFF = [250, 600, 1400]   // bounded: ~2.3 s of quiet retrying, then report

async function once(method, path, body) {
  let res
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(KIND.OFFLINE, null, 0)
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = data.detail || data.error
    throw new ApiError(kindFor(res.status), typeof detail === 'string' ? detail : null, res.status)
  }
  return data
}

async function request(method, path, body, { retries = BACKOFF.length } = {}) {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await once(method, path, body)
    } catch (e) {
      if (!e.transient || attempt >= retries) throw e
      await sleep(BACKOFF[Math.min(attempt, BACKOFF.length - 1)])
    }
  }
}

export const api = {
  base: BASE,
  get: (p, opts) => request('GET', p, null, opts),
  // A write is retried too, but less: these endpoints are idempotent in this
  // prototype (start/reset/acknowledge), so a repeat during a restart is safe.
  post: (p, b, opts) => request('POST', p, b || {}, { retries: 1, ...opts }),
  put: (p, b, opts) => request('PUT', p, b || {}, { retries: 1, ...opts }),
  health: () => once('GET', '/api/health'),
}
