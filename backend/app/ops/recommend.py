"""Response recommendation engine — PROTOTYPE recommended response.
These are demonstration recommendations, never legal or official evacuation orders."""

ACTIONS = {
    "STABLE": ["Continue routine monitoring."],
    "WATCH": ["Increase observation frequency at this zone.", "Check that roadside and cut-slope drains are clear.",
              "Confirm the simulated sensor station is reporting normally."],
    "PREPARE": ["Alert the district emergency operations centre.", "Pre-position a response team at the nearest staging point.",
                "Review the prototype evacuation sector and safe zones.", "Restrict heavy vehicles on the road below the slope."],
    "EVACUATE": ["Alert local authorities.", "Notify exposed residents in the affected zone.",
                 "Restrict access to the identified danger zone.", "Position response teams at the staging point.",
                 "Prepare evacuation to the prototype safe zones, if authorised."],
    "EMERGENCY": ["Alert local authorities immediately.", "Notify exposed residents.",
                  "Restrict access to the identified danger zone.", "Position response teams.",
                  "Initiate evacuation protocol if authorised by the competent authority.",
                  "Monitor deformation continuously."],
}
LABEL = "Prototype recommended response — for demonstration, not an official order."


def for_state(state: str) -> dict:
    return {"label": LABEL, "actions": ACTIONS[state]}
