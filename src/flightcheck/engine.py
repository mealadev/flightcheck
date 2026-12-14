"""Airborne flight segmentation and deterministic diagnostic rule runner."""

from __future__ import annotations

import numpy as np

from flightcheck.models import (
    FlightSegment,
    FlightThresholds,
    IncidentReport,
    TelemetryBundle,
)
from flightcheck.rules import ALL_RULES


def segment_airborne_windows(bundle: TelemetryBundle) -> list[FlightSegment]:
    """Extract contiguous airborne segments (armed == 1 and in_air == 1)."""
    if bundle.status_ts is not None and len(bundle.status_ts) > 0:
        ts = np.asarray(bundle.status_ts, dtype=float)
        armed = (
            np.asarray(bundle.armed, dtype=float) > 0.5
            if bundle.armed is not None
            else np.ones(len(ts), dtype=bool)
        )
        in_air = (
            np.asarray(bundle.in_air, dtype=float) > 0.5
            if bundle.in_air is not None
            else armed
        )
        active = armed & in_air

        segments: list[FlightSegment] = []
        in_seg = False
        start_t = 0.0
        for i, flag in enumerate(active):
            if flag and not in_seg:
                in_seg = True
                start_t = float(ts[i])
            elif not flag and in_seg:
                in_seg = False
                end_t = float(ts[i - 1])
                if end_t > start_t:
                    segments.append(FlightSegment(index=len(segments) + 1, start_s=start_t, end_s=end_t))
        if in_seg:
            end_t = float(ts[-1])
            if end_t > start_t:
                segments.append(FlightSegment(index=len(segments) + 1, start_s=start_t, end_s=end_t))
        if segments:
            return segments

    # Fallback: span full telemetry time bounds if status flags are absent
    starts: list[float] = []
    ends: list[float] = []
    for arr in (bundle.imu_ts, bundle.mag_ts, bundle.actuator_ts, bundle.ekf_ts, bundle.batt_ts):
        if arr is not None and len(arr) > 0:
            starts.append(float(arr[0]))
            ends.append(float(arr[-1]))
    if starts and ends and max(ends) > min(starts):
        return [FlightSegment(index=1, start_s=min(starts), end_s=max(ends))]
    return []


class DiagnosticEngine:
    def __init__(self, thresholds: FlightThresholds | None = None):
        self.thresholds = thresholds or FlightThresholds()

    def analyze(self, bundle: TelemetryBundle) -> IncidentReport:
        segments = segment_airborne_windows(bundle)
        findings = []
        executed: list[str] = []

        for rule_id, _desc, rule_fn in ALL_RULES:
            executed.append(rule_id)
            findings.extend(rule_fn(bundle, segments, self.thresholds))

        findings.sort(key=lambda f: (-f.severity.rank, f.start_s, f.rule_id))

        return IncidentReport(
            flight_id=bundle.flight_id,
            segments=segments,
            findings=findings,
            rules_executed=executed,
            metadata=bundle.metadata,
        )
