"""FC-EKF-001: EKF innovation test-ratio divergence and sensor cross-correlation detector."""

from __future__ import annotations

import numpy as np

from flightcheck.models import Finding, FlightSegment, FlightThresholds, Severity, TelemetryBundle


def _contiguous_runs(ts: np.ndarray, mask: np.ndarray) -> list[tuple[float, float, float]]:
    """Return (start_s, end_s, peak_val) for contiguous True runs."""
    runs: list[tuple[float, float, float]] = []
    in_run = False
    start_idx = 0
    for i, flag in enumerate(mask):
        if flag and not in_run:
            in_run = True
            start_idx = i
        elif not flag and in_run:
            in_run = False
            runs.append((float(ts[start_idx]), float(ts[i - 1]), start_idx))
    if in_run:
        runs.append((float(ts[start_idx]), float(ts[-1]), start_idx))
    return runs


def check_ekf(
    bundle: TelemetryBundle,
    segments: list[FlightSegment],
    thresholds: FlightThresholds,
) -> list[Finding]:
    if bundle.ekf_ts is None or len(bundle.ekf_ts) < 5:
        return []

    ts = np.asarray(bundle.ekf_ts, dtype=float)
    channels = {
        "velocity": bundle.vel_test_ratio,
        "position": bundle.pos_test_ratio,
        "altitude": bundle.hgt_test_ratio,
        "heading": bundle.mag_test_ratio,
    }
    available = {k: np.asarray(v, dtype=float) for k, v in channels.items() if v is not None and len(v) == len(ts)}
    if not available:
        return []

    findings: list[Finding] = []

    for seg in segments:
        seg_mask = (ts >= seg.start_s) & (ts <= seg.end_s)
        if np.sum(seg_mask) < 5:
            continue
        t_seg = ts[seg_mask]

        for ch_name, series in available.items():
            s_seg = series[seg_mask]
            warn_mask = s_seg >= thresholds.ekf_ratio_warn

            in_run = False
            start_i = 0
            for i, flag in enumerate(warn_mask):
                if flag and not in_run:
                    in_run = True
                    start_i = i
                elif (not flag or i == len(warn_mask) - 1) and in_run:
                    end_i = i if flag else i - 1
                    in_run = False
                    t_start = float(t_seg[start_i])
                    t_end = float(t_seg[end_i])
                    dur = t_end - t_start
                    peak = float(np.max(s_seg[start_i : end_i + 1]))

                    if dur >= thresholds.ekf_min_duration_s or peak >= thresholds.ekf_ratio_crit:
                        is_crit = peak >= thresholds.ekf_ratio_crit
                        sev = Severity.CRITICAL if is_crit else Severity.WARNING
                        thresh = thresholds.ekf_ratio_crit if is_crit else thresholds.ekf_ratio_warn

                        suspect = "EKF state estimator"
                        gps_note = ""
                        if ch_name in ("velocity", "position") and bundle.gps_ts is not None:
                            g_ts = np.asarray(bundle.gps_ts, dtype=float)
                            g_mask = (g_ts >= t_start - 1.0) & (g_ts <= t_end + 1.0)
                            if np.any(g_mask):
                                max_hdop = float(np.max(bundle.gps_hdop[g_mask])) if bundle.gps_hdop is not None else 0.0
                                min_sats = int(np.min(bundle.gps_sats[g_mask])) if bundle.gps_sats is not None else 99
                                if max_hdop > 2.2 or min_sats < 7:
                                    suspect = "GNSS / GPS receiver"
                                    gps_note = f" Coincided with GPS degradation (HDOP={max_hdop:.2f}, sats={min_sats})."
                        elif ch_name == "heading":
                            suspect = "Magnetometer / Compass"
                        elif ch_name == "altitude":
                            suspect = "Barometer / Rangefinder"

                        findings.append(
                            Finding(
                                rule_id="FC-EKF-001",
                                title=f"EKF {ch_name.capitalize()} Innovation Divergence",
                                subsystem=f"EKF ({suspect})",
                                severity=sev,
                                start_s=t_start,
                                end_s=t_end,
                                peak_value=peak,
                                threshold=thresh,
                                unit="test ratio",
                                summary=(
                                    f"EKF {ch_name} innovation test ratio peaked at {peak:.2f} "
                                    f"over {dur:.1f}s.{gps_note}"
                                ),
                                evidence={
                                    "segment": seg.index,
                                    "channel": ch_name,
                                    "peak_test_ratio": round(peak, 3),
                                    "duration_s": round(dur, 2),
                                    "probable_sensor": suspect,
                                },
                                remediation=f"Inspect {suspect} logs around {t_start:.1f}s–{t_end:.1f}s for sensor dropouts, multipath, or innovation variance spikes.",
                            )
                        )

    return findings
