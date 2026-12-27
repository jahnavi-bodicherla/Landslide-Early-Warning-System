"""The platform's mutable state, in ONE object.

Every dictionary and list that must stay synchronised lives here. The platform
never mutates these collections into existence: a restart builds a complete new
`PlatformState` off to the side and swaps it in with a single assignment, so an
API request can only ever observe a fully-built state.

`STATE_FIELDS` is what `Platform.__getattr__` / `__setattr__` delegate, so
existing code (routes, ops modules, the demo director) keeps using
`platform.zones`, `platform.alerts` and so on unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields


@dataclass
class PlatformState:
    generation: int = 0
    seeded_at: str | None = None
    ready: bool = False

    zones: dict = field(default_factory=dict)
    readings: dict = field(default_factory=dict)
    prev_readings: dict = field(default_factory=dict)
    health: dict = field(default_factory=dict)
    assessments: dict = field(default_factory=dict)
    recent: dict = field(default_factory=dict)
    memory: dict = field(default_factory=dict)
    frames: dict = field(default_factory=dict)
    daily: dict = field(default_factory=dict)

    alerts: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    sos: list = field(default_factory=list)
    incidents: list = field(default_factory=list)
    emergencies: list = field(default_factory=list)
    notifications: list = field(default_factory=list)
    scenario_runs: list = field(default_factory=list)
    teams: list = field(default_factory=list)

    inc_counters: dict = field(default_factory=dict)
    # Alert numbering belongs to the generation that owns the alerts. Keeping it
    # here stops the seeded alerts and the runtime ones using separate counters
    # and colliding on the same id.
    alert_counter: int = 0
    guard_activations: int = 0

    def zone_ids(self) -> set[str]:
        return set(self.zones)

    def is_consistent(self) -> bool:
        """Every zone must have its reading, health record and assessment."""
        ids = self.zone_ids()
        return all(ids <= set(getattr(self, name)) for name in
                   ("readings", "health", "assessments", "recent", "memory", "frames", "daily"))


STATE_FIELDS = frozenset(f.name for f in fields(PlatformState))
