"""FC-MAG-001: Compass-throttle electromagnetic interference detector."""

from __future__ import annotations

import numpy as np

from flightcheck.models import Finding, FlightSegment, FlightThresholds, Severity, TelemetryBundle


def check_compass(
    bundle: TelemetryBundle,
    segments: list[FlightSegment],
    thresholds: FlightThresholds,
) -> list[Finding]:
    if (
        bundle.mag_ts is None
        or bundle.mag_x is None
        or bundle.mag_y is None
        or bundle.mag_z is None
        or bundle.actuator_ts is None
        or bundle.throttle is None
    ):
        return []

    mag_ts = np.asarray(bundle.mag_ts, dtype=float)
    mx = np.asarray(bundle.mag_x, dtype=float)
    my = np.asarray(bundle.mag_y, dtype=float)
    mz = np.asarray(bundle.mag_z, dtype=float)
    act_ts = np.asarray(bundle.actuator_ts, dtype=float)
    thr = np.asarray(bundle.throttle, dtype=float)

    if len(mag_ts) < 10 or len(act_ts) < 10:
        return []

    mag_norm = np.sqrt(mx ** 2 + my ** 2 + mz ** 2)
    findings: list[Finding] = []

    for seg in segments:
        t0 = max(seg.start_s, float(mag_ts[0]), float(act_ts[0]))
        t1 = min(seg.end_s, float(mag_ts[-1]), float(act_ts[-1]))
        if t1 - t0 < 2.0:
            continue

        # Resample both signals onto a uniform 10 Hz timebase
        grid = np.arange(t0, t1, 0.1)
        if len(grid) < 20:
            continue

        m_interp = np.interp(grid, mag_ts, mag_norm)
        t_interp = np.interp(grid, act_ts, thr)

        # Require meaningful throttle variation to test coupling
        if np.std(t_interp) < 0.04 or np.std(m_interp) < 1e-6:
            continue

        corr = float(np.corrcoef(m_interp, t_interp)[0, 1])
        baseline_mag = float(np.median(m_interp[t_interp <= np.percentile(t_interp, 25)]))
        if baseline_mag <= 1e-6:
            baseline_mag = float(np.median(m_interp))

        swing_pct = float((np.max(m_interp) - np.min(m_interp)) / baseline_mag * 100.0)

        if abs(corr) >= thresholds.mag_corr_warn and swing_pct >= thresholds.mag_swing_pct_warn:
            is_crit = abs(corr) >= thresholds.mag_corr_crit or swing_pct >= thresholds.mag_swing_pct_crit
            sev = Severity.CRITICAL if is_crit else Severity.WARNING
            thresh = thresholds.mag_corr_crit if is_crit else thresholds.mag_corr_warn

            findings.append(
                Finding(
                    rule_id="FC-MAG-001",
                    title="Compass-Throttle Electromagnetic Interference",
                    subsystem="Magnetometer / Power",
                    severity=sev,
                    start_s=t0,
                    end_s=t1,
                    peak_value=abs(corr),
                    threshold=thresh,
                    unit="|r| correlation",
                    summary=(
                        f"Magnetic field norm strongly coupled with throttle (r={corr:+.2f}, "
                        f"field swing {swing_pct:.1f}%)."
                    ),
                    evidence={
                        "segment": seg.index,
                        "pearson_r": round(corr, 4),
                        "field_swing_pct": round(swing_pct, 2),
                        "baseline_field_norm": round(baseline_mag, 4),
                    },
                    remediation="Increase physical separation between GPS/compass mast and high-current PDB/ESC wiring, twist power leads, or run compass-motor current compensation.",
                )
            )

    return findings
