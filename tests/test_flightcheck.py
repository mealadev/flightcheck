"""Unit and integration tests for flightcheck."""

import json
from pathlib import Path

from flightcheck.cli import main
from flightcheck.engine import DiagnosticEngine
from flightcheck.loaders import generate_synthetic_flight
from flightcheck.models import FlightThresholds, Severity
from flightcheck.reporters import render_json, render_markdown


def test_healthy_flight_produces_no_findings():
    bundle = generate_synthetic_flight(fault="healthy")
    report = DiagnosticEngine(FlightThresholds(battery_cells=4)).analyze(bundle)
    assert report.status == "HEALTHY"
    assert len(report.segments) == 1
    assert report.segments[0].start_s == 10.0
    assert report.segments[0].end_s == 50.0
    assert report.findings == []


def test_vibration_fault_detected():
    bundle = generate_synthetic_flight(fault="vibration")
    report = DiagnosticEngine().analyze(bundle)
    vib = [f for f in report.findings if f.rule_id == "FC-VIB-001"]
    assert len(vib) == 1
    assert vib[0].severity == Severity.CRITICAL
    assert 35.0 <= vib[0].evidence["dominant_freq_hz"] <= 41.0


def test_compass_throttle_coupling_detected():
    bundle = generate_synthetic_flight(fault="compass")
    report = DiagnosticEngine().analyze(bundle)
    mag = [f for f in report.findings if f.rule_id == "FC-MAG-001"]
    assert len(mag) == 1
    assert mag[0].severity in (Severity.WARNING, Severity.CRITICAL)
    assert mag[0].peak_value > 0.8


def test_ekf_divergence_correlates_gps():
    bundle = generate_synthetic_flight(fault="ekf")
    report = DiagnosticEngine().analyze(bundle)
    ekf = [f for f in report.findings if f.rule_id == "FC-EKF-001"]
    assert len(ekf) >= 1
    assert any("GNSS" in f.subsystem for f in ekf)


def test_battery_sag_and_internal_resistance():
    bundle = generate_synthetic_flight(fault="battery")
    report = DiagnosticEngine(FlightThresholds(battery_cells=4)).analyze(bundle)
    bat = [f for f in report.findings if f.rule_id == "FC-BAT-001"]
    assert len(bat) >= 1
    assert any(f.severity == Severity.CRITICAL for f in bat)


def test_actuator_saturation_detected():
    bundle = generate_synthetic_flight(fault="actuator")
    report = DiagnosticEngine().analyze(bundle)
    act = [f for f in report.findings if f.rule_id == "FC-ACT-001"]
    assert len(act) >= 1
    assert act[0].evidence["motor_index"] == 3


def test_reporters_and_cli_end_to_end(tmp_path: Path):
    log_json = tmp_path / "vib.json"
    rep_json = tmp_path / "report.json"
    rep_md = tmp_path / "report.md"

    assert main(["demo", "--fault", "vibration", "-o", str(log_json)]) == 0
    rc = main(
        [
            "analyze",
            str(log_json),
            "--cells",
            "4",
            "--json",
            str(rep_json),
            "--md",
            str(rep_md),
            "--fail-on",
            "critical",
        ]
    )
    assert rc == 2
    parsed = json.loads(rep_json.read_text(encoding="utf-8"))
    assert parsed["status"] == "CRITICAL"
    assert "Post-Flight Diagnostic Report" in rep_md.read_text(encoding="utf-8")
