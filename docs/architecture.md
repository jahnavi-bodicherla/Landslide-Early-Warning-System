# Architecture — Adaptive Landslide Intelligence & Early Response System

Prototype. Everything described as a sensor, delivery, call or message is simulated.

## 1. Lifecycle

Monitor → detect → validate sensor data → cross-check signals → understand the trajectory → confirm escalation
→ explain → estimate downstream impact → update the risk zone → warn → SOS → people request help (call or message)
→ attach location → authority acknowledges → dispatch → track → resolve → replay.

## 2. Backend layout (`backend/app/`)

| Package | Module | Responsibility |
|---|---|---|
| `engines/` | `zones.py` | 160 prototype zones across 8 states; the 35 original IDs preserved (Mangan Slope = `SK-02`, code `SK-MAN-02`) |
| | `susceptibility.py` | **Engine A.** Weighted terrain index: slope .34, geology .20, land cover .16, history .20, relief .10 → LOW / MODERATE / HIGH / VERY HIGH |
| | `thresholds.py` | Adaptive per-zone threshold profiles, scaled by susceptibility and history; editable via `PUT /api/thresholds/{id}` |
| | `trigger.py` | **Engine B.** Random Forest probability (unchanged model) + rule layer producing four signals |
| | `anomaly.py` | Sensor anomaly engine (sensor / environmental / uncertain) and evidence agreement across sources |
| | `fusion.py` | Fused score (hydro model .42, ground movement .33, susceptibility .25) and the multi-signal confirmation cap |
| | `confidence.py` | Prototype confidence from model margin, availability, agreement and freshness |
| | `explain.py` | Positive and negative explanations |
| | `leadtime.py` | Potential escalation window, or an explicit refusal when evidence is insufficient |
| | `impact.py` | Dynamic risk-zone polygon by state and the impact propagation chain |
| | `pipeline.py` | `assess()` — the single assessment function used everywhere |
| `core/` | `sensors.py` | Simulated stations: five modes, momentum rainfall, lagged soil, deformation driven by saturation; faults change reported values only |
| | `platform.py` | The store and the only ingestion path; escalation memory, alerts, incidents, warnings, SOS, emergency requests, teams, notifications, replay frames, timers |
| `comms/` | `communication_service.py` | Facade for all outbound communication (provider = `SIMULATED`) |
| | `call_simulation.py`, `message_simulation.py` | Call and message state machines |
| | `location_attachment.py` | Attaches zone coordinates; never tracks a device |
| | `emergency_request_service.py`, `incident_report_service.py` | Request entity and report validation |
| `ops/` | `public_warning.py`, `recommend.py`, `response_ops.py`, `notifications.py` | Warning builder, prototype recommendations, teams, notification feed |
| | `analytics.py` | Regional intelligence from a 90-day simulated series run through the real model (batched) |
| | `scenario_lab.py` | What-if runs through `assess()` without storing anything |
| | `demo_director.py` | Hero and no-signal scenarios; stage inputs built from the chosen zone's thresholds |
| `routes/` | `zones`, `operations`, `emergency`, `labs`, `intelligence`, `legacy` | API, split by area |
| `ml/` | unchanged | Dataset, training, predictor, verified metrics |
| `services/` | `sos_service.py` | Retained SOS lifecycle (generated → sent → received → acknowledged → response initiated → resolved), per recipient |

`main.py` runs a 1-second background ticker: due sensor readings, SOS delivery receipts, call progress,
message delivery, team progress and demo auto-advance. A failed tick is logged and the loop continues.

## 2a. State consistency

```
restart ─► _build_state()          builds a whole new PlatformState (no lock held,
              │                     ~0.25 s; one batched model call for 160 zones)
              ▼
        with self._lock:           swap is O(1)
            simulator.clear()
            self._state = new      ◄── the only way state ever changes
```

* `state.py` holds every synchronised collection in one `PlatformState`, plus `generation`, `ready` and an
  `is_consistent()` check that refuses to ship a state where a zone lacks its reading, health or assessment.
* The `RLock` is created once in `Platform.__init__` and survives restarts. Reads and writes run under it;
  `seed()` deliberately does not hold it while building.
* `Platform.__getattr__` / `__setattr__` delegate the state field names, so routes and ops modules keep using
  `platform.zones`, `platform.alerts` and so on.
* `zone_briefs()` builds the whole map payload from one snapshot.
* The demo director keeps no platform dictionaries — only a zone id and its own stages — and fetches state on
  every step. It takes the platform lock when a step touches state and the simulator together.
* Readiness is explicit: while the first seed runs, zone endpoints return **503 with Retry-After**, not 404.

## 3. Assessment

```
reading ─► proximities to site thresholds
        ─► anomaly engine ──► suppressed signals
        ─► Engine B signals: rainfall_anomaly, wetness_increase, deformation_anomaly, acceleration_detected
                  (a signal counts only if raw AND source available AND not suppressed)
        ─► fused score = .42·RF + .33·ground + .25·susceptibility  → score state
        ─► confirmation cap from independent groups
        ─► state = min(score state, cap);  guard reported if cap holds back PREPARE or above
```

| Groups confirmed | Cap |
|---|---|
| none | STABLE |
| 1 | WATCH |
| 2 | PREPARE |
| 3 | EVACUATE |
| 3 + sustained acceleration | EMERGENCY |

Deformation and acceleration both come from the extensometer and form one group. Without that rule, a
deformation-only event reached PREPARE during testing; with it, it stays WATCH and says why.

## 4. Automatic actions on EMERGENCY

`ingest()` opens an incident (if none), builds the simulated public warning (with phone payload and the
risk-zone polygon), generates the SOS to three simulated recipient groups, notifies, and records every step in
the incident timeline and replay frames. Resident calls, messages and reports attach to the active incident, or
open one (`RESIDENT_REPORT`) if none exists.

## 5. Frontend (`frontend/src/`)

| Path | Contents |
|---|---|
| `lib/platform.jsx` | One shared poller (summary, zones, notifications, 3 s). Zone array replaced only when a visible field changes |
| `components/ZoneMap.jsx` | Leaflet + markercluster; markers re-styled in place, never rebuilt; 5 colour modes and 8 overlays |
| `components/primitives.jsx` | Severity ladder, state badge, meters, timeline, sparkline |
| `components/Intel.jsx` | Confirmation, thresholds, explanation, confidence, agreement, exposure, window, memory, readings |
| `components/EmergencyHelp.jsx` | Call / message / report flows with no-signal fallback |
| `components/Phone.jsx`, `Replay.jsx`, `Shell.jsx` | Phone mockup, incident replay (play / pause / reset / scrub), navigation and top bar |
| `pages/` | 14 screens; all but the command centre are lazy-loaded |

Design tokens live in `tailwind.config.js` and `src/index.css`: dark teal-slate base, severity colours used only
for severity and always paired with the state word, IBM Plex Sans / Condensed, hairline sections, and a single
unprompted animation reserved for an active emergency (disabled under reduced motion).

## 6. Replacing simulation with real systems

| Simulated today | Replace in | Nothing else changes because |
|---|---|---|
| Sensor readings | `SensorSimulator.next_reading()` | Readings enter only through `platform.ingest()` |
| Calls and messages | `comms/communication_service.py` | All outbound communication goes through this facade |
| Public warning transmission | `ops/public_warning.py` | Delivery status is a field set by the builder |
| Susceptibility | `engines/susceptibility.py` | Returns the same `{index, class}` contract |
