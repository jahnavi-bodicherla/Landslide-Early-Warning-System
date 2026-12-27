"""Incident reporting from people in the field (PEOPLE -> SYSTEM)."""
from __future__ import annotations
from . import emergency_request_service as ers

SEVERITY_PRIORITY = {"CRITICAL": "P1", "HIGH": "P1", "MODERATE": "P2", "LOW": "P3"}


def validate(incident_type: str, severity: str) -> tuple[str, str]:
    t = incident_type if incident_type in ers.TYPES else "Other"
    s = severity.upper() if severity and severity.upper() in ers.SEVERITIES else "HIGH"
    return t, s
