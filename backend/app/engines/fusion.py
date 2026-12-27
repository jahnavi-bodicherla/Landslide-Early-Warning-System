"""RISK FUSION ENGINE + MULTI-SIGNAL CONFIRMATION ENGINE.

  susceptibility (Engine A) + trigger state (Engine B) -> fused score
  fused score -> score state
  confirmed signals -> confirmation cap
  final state = min(score state, confirmation cap)

The confirmation rule is the false-alarm guard: one abnormal sensor can never
produce an emergency on its own. It counts INDEPENDENT EVIDENCE GROUPS, not
signals — deformation and acceleration both come from the extensometer, so
together they are one piece of evidence, not two.

  groups: hydro-meteorological (rainfall), hydrological (wetness), ground (movement)

  nothing confirmed                                   STABLE
  one group                                           WATCH
  two groups                                          PREPARE
  all three groups                                    EVACUATE
  all three groups + sustained acceleration           EMERGENCY

This is a PROTOTYPE decision rule, not an official warning threshold.
"""

from __future__ import annotations

from .states import RANK, STATES

WEIGHTS = {"hydro_model": 0.42, "ground_movement": 0.33, "susceptibility": 0.25}
SCORE_BANDS = [("STABLE", 0), ("WATCH", 25), ("PREPARE", 45), ("EVACUATE", 62), ("EMERGENCY", 78)]


GROUPS = {
    "hydro-meteorological": ["rainfall_anomaly"],
    "hydrological": ["wetness_increase"],
    "ground movement": ["deformation_anomaly", "acceleration_detected"],
}


def evidence_groups(signals: dict) -> dict:
    return {g: any(signals[k]["confirmed"] for k in keys) for g, keys in GROUPS.items()}


def confirmation_cap(signals: dict) -> tuple[str, str]:
    groups = evidence_groups(signals)
    n = sum(groups.values())
    accel = signals["acceleration_detected"]["confirmed"]
    if n == 3 and accel:
        return "EMERGENCY", "All three independent evidence groups confirmed, with sustained acceleration."
    if n == 3:
        return "EVACUATE", "Rainfall, wetness and ground movement independently confirmed; acceleration not yet confirmed."
    if n == 2:
        return "PREPARE", "Two independent evidence groups confirmed."
    if n == 1:
        only = next(g for g, v in groups.items() if v)
        return "WATCH", (f"Only the {only} group is abnormal — a single source is not enough to escalate"
                         + (" (deformation and acceleration come from the same instrument)." if only == "ground movement" else "."))
    return "STABLE", "No abnormal signal confirmed."


def fuse(zone: dict, trig: dict, prox: dict) -> dict:
    hydro = trig["rf"]["probability"] * 100
    ground = min(100.0, 0.6 * min(prox["deformation"], 150) / 1.5 + 0.4 * min(prox["acceleration"], 150) / 1.5)
    sus = zone["susceptibility"]["index"] * 100
    score = WEIGHTS["hydro_model"] * hydro + WEIGHTS["ground_movement"] * ground + WEIGHTS["susceptibility"] * sus
    score = int(round(min(100, score)))
    score_state = "STABLE"
    for name, floor in SCORE_BANDS:
        if score >= floor:
            score_state = name
    cap, cap_reason = confirmation_cap(trig["signals"])
    final = STATES[min(RANK[score_state], RANK[cap])]
    # The guard is reported when it actually holds back a meaningful escalation
    # (PREPARE or above), not every time a calm zone's score sits near a band edge.
    guard = RANK[score_state] > RANK[cap] and RANK[score_state] >= RANK["PREPARE"]
    return {
        "score": score,
        "components": {"hydro_model": round(hydro, 1), "ground_movement": round(ground, 1), "susceptibility": round(sus, 1)},
        "weights": WEIGHTS,
        "score_state": score_state,
        "confirmation_cap": cap,
        "evidence_groups": evidence_groups(trig["signals"]),
        "confirmation_reason": cap_reason,
        "state": final,
        "guard_active": guard,
        "guard_note": (f"Fused score suggested {score_state}, but the multi-signal rule only confirms {cap}. "
                       "Escalation held back by the false-alarm guard.") if guard else None,
        "notice": "Prototype decision rule, not an official warning threshold.",
    }
