# Adaptive Landslide Intelligence & Early Response System

**Prototype by Idea2Forge — Smart India Hackathon 2026**

An adaptive landslide intelligence and two-way early-response platform for the North Eastern Region of India.
It monitors 160 simulated slope zones, confirms whether risk is genuinely escalating, explains why, estimates the
affected area, issues a simulated geo-targeted warning, lets people request help, and tracks the response to resolution.

> **Prototype.** All monitoring zones, sensor readings (including deformation), public warnings, SOS delivery,
> calls, messages and acknowledgements are **simulated**. Nothing is sent to any phone, police station or
> disaster-management authority. Thresholds are prototype site profiles, not official warning thresholds.

---

## 1. Run it (Windows)

```bat
:: Backend — terminal 1
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
:: → http://127.0.0.1:8000/docs

:: Frontend — terminal 2
cd frontend
npm install
npm run dev
:: → http://localhost:5173
```

The trained model ships in `backend/trained_models/`. Only retrain if you delete it: `python -m app.ml.train_model`.
MongoDB is optional; without it the platform runs in memory (System health shows `Database: FALLBACK`).

## 2. The hero demonstration (about 3 minutes)

Open **Demo mode**, keep *Full lifecycle (hero)* and *Mangan Slope*, press **Start demo**, then **Next stage**
(or **Auto-play**). Every state is computed by the engines from the stage inputs.

| Stage | What the judges see |
|---|---|
| Normal → Rainfall → Wetness → Ground movement → Acceleration | STABLE → WATCH → PREPARE → EVACUATE → EMERGENCY on the ladder; confirmation checklist fills; risk zone grows on the map |
| Public warning and SOS | Phone notification pops up; dissemination timeline; SOS to three simulated recipient groups |
| Resident calls — no signal | Call fails; message fallback offered |
| Message fallback | Message sent with zone location attached; delivery receipt |
| Acknowledge → Dispatch | Police acknowledgement; four simulated teams dispatched, then on scene |
| Conditions ease → Resolved | Zone returns to STABLE; incident closed; **Replay** appears |

*No-signal emergency* runs the communication story on its own. Any zone can be chosen — the scenario is built
from that zone's own thresholds. **Reset demo** returns to the opening state; no database editing is ever needed.

Also worth showing: **Monitoring → Deformation event** (stays WATCH — the false-alarm guard, with the reason),
**Monitoring → Soil probe stuck at 99%** (flagged as likely sensor anomaly, zone stays STABLE), and **Scenario lab**.

## 3. Architecture

```
Simulated sensor stations (core/sensors.py)          Emergency requests from people (comms/)
            │                                                   │
            ▼                                                   │
 platform.ingest()  — the ONLY path that changes a risk state   │
            │                                                   │
  engines/pipeline.assess()                                     │
    anomaly.py       sensor anomaly engine + source agreement   │
    trigger.py       ENGINE B: Random Forest (hydro-met) + rules│
    susceptibility   ENGINE A: terrain vulnerability (static)   │
    fusion.py        fused score + MULTI-SIGNAL CONFIRMATION    │
    confidence.py    prototype confidence, evidence quality     │
    explain.py       why this warning / why not escalated       │
    leadtime.py      potential escalation window (or refuses)   │
    impact.py        dynamic risk zone + downstream chain       │
            │                                                   │
            ▼                                                   ▼
  escalation memory ─ alerts ─ incident ─ public warning ─ SOS ─ emergency call/message/report
                                   │
                        response teams (ops/) ─ timeline ─ replay frames ─ resolution
```

**Confirmation rule** (the false-alarm guard). The state is capped by *independent evidence groups*:
hydro-meteorological (rainfall), hydrological (wetness), ground movement (deformation + acceleration — one
instrument, so one group). One group → WATCH, two → PREPARE, three → EVACUATE, three with sustained
acceleration → EMERGENCY. Final state = min(fused-score state, confirmation cap).

**The Random Forest is unchanged.** It remains engine B's hydro-meteorological component. Deformation is handled
by transparent rules because there is no training data for it; no accuracy is claimed for that part.

Full detail: [`docs/architecture.md`](docs/architecture.md).

## 4. Model metrics (unchanged, measured)

Random Forest, 11 features, synthetic prototype dataset, 4,800 train / 1,200 test:
accuracy **83.8%**, precision **72.8%**, recall **72.4%**, F1 **72.6%**, ROC-AUC **0.900**,
5-fold CV ROC-AUC **0.897 ± 0.011**. The 30/90-day windows showed no measurable gain in a controlled ablation.
These numbers were not re-derived after the redesign because the model did not change.

## 5. API

Interactive docs at `/docs`. Main endpoints:

| Area | Endpoints |
|---|---|
| Zones | `GET /api/monitoring-zones`, `GET /api/monitoring-zones/{id}`, `GET /api/risk-state/{id}`, `GET /api/sensor-stream/{id}` (+ `/start`, `/stop`, `/tick`, `/fault`), `GET\|PUT /api/thresholds/{id}`, `GET /api/data-health/{id}`, `GET /api/explanation/{id}`, `GET /api/exposure/{id}` |
| Incident command | `GET\|POST /api/incidents`, `GET /api/incidents/{id}`, `/replay`, `/resolve`, `/dispatch`, `GET /api/response/{incident_id}`, `GET /api/response-teams`, `GET /api/alerts` (+ acknowledge/resolve) |
| Warnings and SOS | `POST /api/public-warning/generate`, `GET /api/public-warning/{id}`, `GET /api/public-warnings`, `POST /api/sos/generate`, `POST /api/sos/{id}/acknowledge\|respond\|resolve\|receive` |
| Emergency help | `POST /api/emergency/call`, `/message`, `/report`, `/simulate-call-failure`, `/simulate-message-delivery`; `GET /api/emergency/{id}`, `/timeline`; `POST /api/emergency/{id}/acknowledge\|dispatch\|resolve\|location` |
| Labs | `POST /api/scenario/run`, `POST /api/demo/start\|next\|auto\|reset`, `GET /api/demo/status` |
| Intelligence | `GET /api/summary`, `/api/regional-intelligence?window=7\|30\|90`, `/api/ai-intelligence`, `/api/system-health`, `/api/notifications` |
| Compatibility | `/api/health`, `/api/locations`, `/api/locations/{id}`, `/api/history/{id}`, `/api/predict`, `/api/model/*` still work |

## 6. Database

MongoDB when available, in-memory otherwise (same behaviour). Collections: `monitoring_zones`,
`sensor_readings`, `risk_assessments`, `alerts`, `public_warnings`, `incidents`, `sos_events`,
`response_actions`, `notifications`, `emergency_requests`, `threshold_profiles`. Scenario runs, data quality
and communication events are held in the platform store and exposed through the API.

## 7. State consistency and restarts

All mutable state lives in one `PlatformState` object (`backend/app/core/state.py`). A restart builds a
**complete new state off to the side** and swaps it in with a single assignment, under a lock created once in
`Platform.__init__` that survives every restart. While the rebuild runs, the previous state keeps serving every
request, so there is no window in which a half-built platform is visible: no KeyError, and no 404 for a zone
that exists. Every method takes its own snapshot (`st = self._state`) and uses it for the whole call.

The backend logs `DEMO RESTART STARTED` → `STATE REBUILT` → `STATE SWAPPED` → `DEMO READY` for each restart.
`GET /api/health` reports `ready`, `rebuilding` and the state `generation`.

The frontend classifies failures instead of calling everything a dead backend: 503 means "Synchronizing demo…",
transient failures are retried quietly (3 bounded backoff attempts), and "Backend connection unavailable"
appears only after three consecutive polls genuinely fail.

## 8. Tests

```bat
:: Backend must be running on :8000 for both
cd frontend
npm test
```

* `tests/smoke.test.jsx` renders all 16 routes against the live backend and fails on any runtime or React error.
* `tests/flow.test.jsx` drives the no-signal hero flow through the UI (call → no signal → fallback → message with location → delivery).
* `tests/map.test.jsx` checks the Risk Map mounts exactly one Leaflet map with a positioned, sized container, zoom
  controls and markers from the live API, and that broken coordinates are skipped rather than crashing it.
* `tests/restart.test.jsx` clicks Start demo and asserts the restart progress appears and no false
  "Backend not reachable" ever shows.

Backend stress script (restart repeatedly while hammering the read endpoints):

```bat
python /tmp/audit.py      :: see tools/ notes in docs/architecture.md
```

All 21 tests pass. They run in jsdom, so they verify behaviour, not appearance — check the visuals in a browser.

## 9. Frontend routes

`/command-centre` `/risk-intelligence` `/monitoring` `/incidents` `/alerts` `/public-warnings`
`/response-operations` `/scenario-lab` `/regional-intelligence` `/ai-intelligence` `/data-health`
`/location/:id` `/demo` `/about`. Old routes (`/dashboard`, `/map`, `/sos`, `/analytics`, `/model`, `/presentation` …) redirect.

## 10. Known limitations

* Synthetic training data; no spatial or temporal validation; confidence is a heuristic, not calibrated.
* Susceptibility is a weighted terrain index, not a trained susceptibility model; no geology/land-cover rasters.
* Deformation, crack, tilt and vibration are simulated; the deformation rules have no measured accuracy.
* Risk-zone boundaries are prototype ellipses, not runout modelling. Settlement positions and populations are prototype estimates.
* Escalation windows are in **simulated hours** (the demo compresses time) and are trend extrapolations only.
* Regional history cannot contain EMERGENCY days (acceleration is only observable in live streams); response times are measured from this session only.
* Road layer shows road names only — there is no road geometry.
* State is in memory per backend process; restarting resets it. Single-operator prototype, no authentication.
* Map tiles come from OpenStreetMap and need internet access; zone data does not. If tiles fail, the map says so
  and still shows markers and risk data.
* A restart clears everything by design: incidents, warnings, SOS and sensor streams from the previous run are gone.
* State is per backend process and is not persisted, so restarting uvicorn also resets it.
