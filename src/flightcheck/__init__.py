"""flightcheck: Automated post-flight root-cause diagnostics for UAV telemetry."""

__version__ = "1.0.0"

from flightcheck.engine import DiagnosticEngine
from flightcheck.loaders import load_telemetry
from flightcheck.models import (
    Finding,
    FlightSegment,
    FlightThresholds,
    IncidentReport,
    Severity,
    TelemetryBundle,
)

__all__ = [
    "__version__",
    "DiagnosticEngine",
    "Finding",
    "FlightSegment",
    "FlightThresholds",
    "IncidentReport",
    "Severity",
    "TelemetryBundle",
    "load_telemetry",
]
