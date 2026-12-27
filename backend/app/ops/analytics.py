"""Regional intelligence.

The 90-day series is PROTOTYPE SIMULATED HISTORY: the deterministic daily
rainfall series for every zone, run through the real Random Forest (batched)
and the real confirmation rule. Ground-movement acceleration is not simulated
at daily resolution, so the history cannot contain EMERGENCY days — the chart
says so rather than inventing them.

Response and acknowledgement times come ONLY from incidents handled in this
session. No historical incidents are fabricated.
"""

from __future__ import annotations

from datetime import datetime

import numpy as np

from ..core.sensors import baseline_reading
from ..engines import fusion, thresholds as T
from ..engines.states import RANK, STATES
from ..ml.predictor import predictor

_cache: dict = {}


def _signals(zone: dict, prox: dict) -> dict:
    raw = {"rainfall_anomaly": prox["rainfall"] >= 70, "wetness_increase": prox["wetness"] >= 88,
           "deformation_anomaly": prox["deformation"] >= 60, "acceleration_detected": False}
    return {k: {"confirmed": v} for k, v in raw.items()}


def build(platform) -> dict:
    key = platform.seeded_at
    if _cache.get("key") == key:
        return _cache["data"]
    rows, idx = [], []
    for zid, z in platform.zones.items():
        for d in platform.daily[zid]:
            r = baseline_reading(z, d)
            rows.append(r)
            idx.append((zid, d["date"], r))
    probs = predictor.predict_many(rows)
    days: dict[str, list] = {}
    for (zid, date, r), p in zip(idx, probs):
        z = platform.zones[zid]
        prox = T.threshold_status(r, z["thresholds"])
        sig = _signals(z, prox)
        ground = min(100.0, 0.6 * min(prox["deformation"], 150) / 1.5)
        score = int(round(fusion.WEIGHTS["hydro_model"] * p * 100 + fusion.WEIGHTS["ground_movement"] * ground
                          + fusion.WEIGHTS["susceptibility"] * z["susceptibility"]["index"] * 100))
        s_state = "STABLE"
        for name, floor in fusion.SCORE_BANDS:
            if score >= floor:
                s_state = name
        cap, _ = fusion.confirmation_cap(sig)
        state = STATES[min(RANK[s_state], RANK[cap])]
        days.setdefault(date, []).append({
            "zone_id": zid, "state_name": z["state"], "state": state, "score": score,
            "rain": r["rainfall_24h"], "soil": r["soil_moisture"],
            "guard": RANK[s_state] > RANK[cap] and RANK[s_state] >= 2,
            "signals": [k for k, v in sig.items() if v["confirmed"]],
        })
    data = {"dates": sorted(days), "days": days}
    _cache.update(key=key, data=data)
    return data


def regional(platform, window: int) -> dict:
    h = build(platform)
    dates = h["dates"][-window:]
    trend, dist, per_state, top, sig_counts = [], {s: 0 for s in STATES}, {}, {}, {}
    guard_total = 0
    prev_states: dict[str, str] = {}
    escalations = 0
    for d in dates:
        recs = h["days"][d]
        counts = {s: 0 for s in STATES}
        for r in recs:
            counts[r["state"]] += 1
            dist[r["state"]] += 1
            ps = per_state.setdefault(r["state_name"], {"state": r["state_name"], "score_sum": 0, "n": 0, "warning_days": 0})
            ps["score_sum"] += r["score"]
            ps["n"] += 1
            if RANK[r["state"]] >= 2:
                ps["warning_days"] += 1
                top[r["zone_id"]] = top.get(r["zone_id"], 0) + 1
            for s in r["signals"]:
                sig_counts[s] = sig_counts.get(s, 0) + 1
            guard_total += int(r["guard"])
            if r["zone_id"] in prev_states and RANK[r["state"]] > RANK[prev_states[r["zone_id"]]]:
                escalations += 1
            prev_states[r["zone_id"]] = r["state"]
        trend.append({
            "date": d[5:], "watch_or_above": sum(counts[s] for s in STATES[1:]),
            "prepare_or_above": sum(counts[s] for s in STATES[2:]),
            "mean_rainfall_24h": round(float(np.mean([r["rain"] for r in recs])), 1),
            "guard_activations": sum(int(r["guard"]) for r in recs),
            **{s.lower(): counts[s] for s in STATES},
        })

    states_live = {}
    for zid, a in platform.assessments.items():
        sn = platform.zones[zid]["state"]
        st = states_live.setdefault(sn, {s: 0 for s in STATES})
        st[a["state"]] += 1

    labels = {"rainfall_anomaly": "Rainfall anomaly", "wetness_increase": "Wetness increase",
              "deformation_anomaly": "Deformation anomaly", "acceleration_detected": "Acceleration"}
    top_list = sorted(top.items(), key=lambda kv: -kv[1])[:10]

    # --- session-only response metrics (never fabricated)
    ack_times, resp_times, sos_stages = [], [], {}
    for inc in platform.incidents:
        opened = datetime.fromisoformat(inc["opened_at"])
        for t in inc["timeline"]:
            ts = datetime.fromisoformat(t["at"])
            if "acknowledged" in t["event"].lower() and ts >= opened:
                ack_times.append((ts - opened).total_seconds())
                break
        for t in inc["timeline"]:
            ts = datetime.fromisoformat(t["at"])
            if "dispatched" in t["event"].lower() and ts >= opened:
                resp_times.append((ts - opened).total_seconds())
                break
    for s in platform.sos:
        sos_stages[s["status"]] = sos_stages.get(s["status"], 0) + 1

    health_counts = {}
    for zh in platform.health.values():
        for v in zh.values():
            health_counts[v["status"]] = health_counts.get(v["status"], 0) + 1

    return {
        "window_days": window,
        "label": "Prototype simulated history — deterministic daily series run through the deployed model and confirmation rule.",
        "history_note": "Daily history cannot contain EMERGENCY days: acceleration is only observable in live sensor streams.",
        "state_distribution": [{"state": s, "zone_days": dist[s]} for s in STATES],
        "trend": trend,
        "state_wise": [{"state": v["state"], "average_score": round(v["score_sum"] / v["n"], 1),
                        "warning_days": v["warning_days"], "current": states_live.get(v["state"], {})}
                       for v in sorted(per_state.values(), key=lambda x: -x["score_sum"] / x["n"])],
        "top_escalating": [{"zone_id": zid, "name": platform.zones[zid]["name"], "state_name": platform.zones[zid]["state"],
                            "warning_days": n, "current_state": platform.assessments[zid]["state"]} for zid, n in top_list],
        "signal_frequency": [{"signal": labels[k], "zone_days": v} for k, v in sorted(sig_counts.items(), key=lambda kv: -kv[1])],
        "escalations": escalations,
        "guard_activations": guard_total,
        "sensor_health": [{"status": k, "instruments": v} for k, v in health_counts.items()],
        "session": {
            "label": "Measured in this session only — no historical incidents are fabricated.",
            "incidents": len(platform.incidents),
            "mean_ack_seconds": round(float(np.mean(ack_times)), 1) if ack_times else None,
            "mean_response_seconds": round(float(np.mean(resp_times)), 1) if resp_times else None,
            "sos_lifecycle": [{"status": k, "count": v} for k, v in sos_stages.items()],
            "public_warnings": len(platform.warnings),
            "emergency_requests": len(platform.emergencies),
        },
    }
