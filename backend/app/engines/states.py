"""The five user-facing risk states. Colour is never the only signal: every
state carries a label and a plain-language meaning."""

STATES = ["STABLE", "WATCH", "PREPARE", "EVACUATE", "EMERGENCY"]
RANK = {s: i for i, s in enumerate(STATES)}
MEANING = {
    "STABLE": "No confirmed escalation. Routine monitoring.",
    "WATCH": "One signal abnormal. Increased monitoring.",
    "PREPARE": "Two signals confirmed. Prepare response resources.",
    "EVACUATE": "Rain, wetness and ground movement confirmed. Prototype recommendation: prepare to move people out of the zone.",
    "EMERGENCY": "Accelerating ground movement confirmed with rain and saturation. Prototype emergency response.",
}
# Legacy 4-band label derived from the RF score, kept for the old API.
def legacy_band(score: int) -> str:
    return "LOW" if score <= 30 else "MODERATE" if score <= 50 else "HIGH" if score <= 75 else "CRITICAL"
