"""FC-ACT-001: Motor output saturation and thrust asymmetry detector."""

from __future__ import annotations

import numpy as np

from flightcheck.models import Finding, FlightSegment, FlightThresholds, Severity, TelemetryBundle


def check_actuators(
    bundle: TelemetryBundle,
    segments: list[FlightSegment],
    thresholds: FlightThresholds,
) -> list[Finding]:
    if bundle.actuator_ts is None or bundle.motors is None:
        return []

    ts = np.asarray(bundle.actuator_ts, dtype=float)
    motors = np.asarray(bundle.motors, dtype=float)
    if motors.ndim != 2 or len(ts) < 5 or motors.shape[1] < 2:
        return []

    findings: list[Finding] = []
    num_motors = motors.shape[1]

    for seg in segments:
        mask = (ts >= seg.start_s) & (ts <= seg.end_s)
        if np.sum(mask) < 5:
            continue
        t_seg = ts[mask]
        m_seg = motors[mask]

        # 1. Sustained individual motor saturation
        for m_idx in range(num_motors):
            sat_mask = m_seg[:, m_idx] >= thresholds.motor_sat_threshold
            if not np.any(sat_mask):
                continue
            sat_ts = t_seg[sat_mask]
            dur = float(sat_ts[-1] - sat_ts[0]) if len(sat_ts) > 1 else 0.0
            peak_out = float(np.max(m_seg[:, m_idx]))
            if dur >= thresholds.motor_sat_duration_s:
                findings.append(
                    Finding(
                        rule_id="FC-ACT-001",
                        title=f"Motor {m_idx + 1} Output Saturation",
                        subsystem="Actuators / Propulsion",
                        severity=Severity.CRITICAL if peak_out >= 0.98 else Severity.WARNING,
                        start_s=float(sat_ts[0]),
                        end_s=float(sat_ts[-1]),
                        peak_value=peak_out * 100.0,
                        threshold=thresholds.motor_sat_threshold * 100.0,
                        unit="% output",
                        summary=(
                            f"Motor {m_idx + 1} exceeded {thresholds.motor_sat_threshold * 100:.0f}% output "
                            f"for {dur:.1f}s (peak {peak_out * 100:.1f}%)."
                        ),
                        evidence={
                            "segment": seg.index,
                            "motor_index": m_idx + 1,
                            "peak_output_pct": round(peak_out * 100.0, 2),
                            "saturation_duration_s": round(dur, 2),
                        },
                        remediation="Check all-up weight (AUW) vs. thrust-to-weight margin, verify ESC calibration/DShot limits, and inspect motor/prop efficiency.",
                    )
                )

        # 2. Persistent thrust asymmetry across motors
        mean_outputs = np.mean(m_seg, axis=0)
        spread = float(np.max(mean_outputs) - np.min(mean_outputs))
        if spread >= thresholds.motor_asymmetry_warn:
            high_m = int(np.argmax(mean_outputs)) + 1
            low_m = int(np.argmin(mean_outputs)) + 1
            findings.append(
                Finding(
                    rule_id="FC-ACT-001",
                    title="Persistent Motor Thrust Asymmetry",
                    subsystem="Actuators / Propulsion",
                    severity=Severity.WARNING,
                    start_s=seg.start_s,
                    end_s=seg.end_s,
                    peak_value=spread * 100.0,
                    threshold=thresholds.motor_asymmetry_warn * 100.0,
                    unit="% spread",
                    summary=(
                        f"Mean motor output spread reached {spread * 100:.1f}% "
                        f"(Motor {high_m} at {mean_outputs[high_m - 1] * 100:.1f}% vs. Motor {low_m} at {mean_outputs[low_m - 1] * 100:.1f}%)."
                    ),
                    evidence={
                        "segment": seg.index,
                        "mean_motor_outputs_pct": [round(float(v) * 100.0, 2) for v in mean_outputs],
                        "highest_motor": high_m,
                        "lowest_motor": low_m,
                    },
                    remediation="Check center-of-gravity (CoG) balance, motor arm twist/leveling, and verify matched propeller pitch/diameter on all arms.",
                )
            )

    return findings
