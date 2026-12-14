"""Structured JSON incident report emitter."""

from __future__ import annotations

import json

from flightcheck.models import IncidentReport


def render_json(report: IncidentReport, indent: int = 2) -> str:
    return json.dumps(report.to_dict(), indent=indent) + "\n"
