"""Core data models, severity definitions, and diagnostic thresholds."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return {"info": 1, "warning": 2, "critical": 3}[self.value]


@dataclass(frozen=True)
class FlightSegment:
    index: int
    start_s: float
    end_s: float

    @property
    def duration_s(self) -> float:
        return max(0.0, self.end_s - self.start_s)


@dataclass
class TelemetryBundle:
    """Normalized multi-rate or uniform-rate telemetry arrays for a single flight."""

    flight_id: str = "unknown"
    metadata: dict[str, Any] = field(default_factory=dict)

    # Status / Flight mode
    status_ts: np.ndarray | None = None
    armed: np.ndarray | None = None
    in_air: np.ndarray | None = None

    # IMU (m/s^2)
    imu_ts: np.ndarray | None = None
    acc_x: np.ndarray | None = None
    acc_y: np.ndarray | None = None
    acc_z: np.ndarray | None = None

    # Magnetometer (Gauss or milligauss; scale-invariant norm & correlation used)
    mag_ts: np.ndarray | None = None
    mag_x: np.ndarray | None = None
    mag_y: np.ndarray | None = None
    mag_z: np.ndarray | None = None

    # Actuators / Throttle (normalized 0.0 - 1.0)
    actuator_ts: np.ndarray | None = None
    throttle: np.ndarray | None = None
    motors: np.ndarray | None = None  # shape (N, num_motors), values in [0.0, 1.0]

    # EKF Innovations (normalized test ratios)
    ekf_ts: np.ndarray | None = None
    vel_test_ratio: np.ndarray | None = None
    pos_test_ratio: np.ndarray | None = None
    hgt_test_ratio: np.ndarray | None = None
    mag_test_ratio: np.ndarray | None = None

    # GPS
    gps_ts: np.ndarray | None = None
    gps_hdop: np.ndarray | None = None
    gps_sats: np.ndarray | None = None

    # Battery
    batt_ts: np.ndarray | None = None
    voltage_v: np.ndarray | None = None
    current_a: np.ndarray | None = None


@dataclass
class FlightThresholds:
    """Configurable thresholds for deterministic root-cause rules."""

    # Battery configuration
    battery_cells: int = 4
    cell_warn_v: float = 3.50
    cell_crit_v: float = 3.30
    internal_res_warn_ohm: float = 0.045
    internal_res_crit_ohm: float = 0.080
    current_step_min_a: float = 8.0

    # Vibration (m/s^2 RMS on Z-axis & spectral concentration ratio)
    vibe_rms_warn: float = 15.0
    vibe_rms_crit: float = 30.0
    vibe_fft_peak_ratio_warn: float = 0.35

    # Compass / Throttle coupling
    mag_corr_warn: float = 0.65
    mag_corr_crit: float = 0.80
    mag_swing_pct_warn: float = 12.0
    mag_swing_pct_crit: float = 25.0

    # EKF Innovation test ratios
    ekf_ratio_warn: float = 0.50
    ekf_ratio_crit: float = 1.00
    ekf_min_duration_s: float = 1.0

    # Actuators / Motors
    motor_sat_threshold: float = 0.90
    motor_sat_duration_s: float = 1.5
    motor_asymmetry_warn: float = 0.15


@dataclass
class Finding:
    rule_id: str
    title: str
    subsystem: str
    severity: Severity
    start_s: float
    end_s: float
    peak_value: float
    threshold: float
    unit: str
    summary: str
    evidence: dict[str, Any] = field(default_factory=dict)
    remediation: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "subsystem": self.subsystem,
            "severity": self.severity.value,
            "start_s": round(self.start_s, 3),
            "end_s": round(self.end_s, 3),
            "duration_s": round(max(0.0, self.end_s - self.start_s), 3),
            "peak_value": round(float(self.peak_value), 4),
            "threshold": round(float(self.threshold), 4),
            "unit": self.unit,
            "summary": self.summary,
            "evidence": self.evidence,
            "remediation": self.remediation,
        }


@dataclass
class IncidentReport:
    flight_id: str
    generator: str = "flightcheck v1.0.0"
    segments: list[FlightSegment] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    rules_executed: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def max_severity(self) -> Severity | None:
        if not self.findings:
            return None
        return max(self.findings, key=lambda f: f.severity.rank).severity

    @property
    def status(self) -> str:
        sev = self.max_severity
        if sev == Severity.CRITICAL:
            return "CRITICAL"
        if sev == Severity.WARNING:
            return "WARNING"
        return "HEALTHY"

    def to_dict(self) -> dict[str, Any]:
        counts = {
            "critical": sum(1 for f in self.findings if f.severity == Severity.CRITICAL),
            "warning": sum(1 for f in self.findings if f.severity == Severity.WARNING),
            "info": sum(1 for f in self.findings if f.severity == Severity.INFO),
        }
        return {
            "generator": self.generator,
            "flight_id": self.flight_id,
            "status": self.status,
            "summary_counts": counts,
            "airborne_segments": [
                {
                    "index": s.index,
                    "start_s": round(s.start_s, 3),
                    "end_s": round(s.end_s, 3),
                    "duration_s": round(s.duration_s, 3),
                }
                for s in self.segments
            ],
            "rules_executed": self.rules_executed,
            "findings": [f.to_dict() for f in self.findings],
            "metadata": self.metadata,
        }
