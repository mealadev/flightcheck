"""FC-BAT-001: Under-load per-cell voltage sag and DC internal resistance estimator."""

from __future__ import annotations

import numpy as np

from flightcheck.models import Finding, FlightSegment, FlightThresholds, Severity, TelemetryBundle


def check_battery(
    bundle: TelemetryBundle,
    segments: list[FlightSegment],
    thresholds: FlightThresholds,
) -> list[Finding]:
    if bundle.batt_ts is None or bundle.voltage_v is None or len(bundle.batt_ts) < 5:
        return []

    ts = np.asarray(bundle.batt_ts, dtype=float)
    volts = np.asarray(bundle.voltage_v, dtype=float)
    amps = np.asarray(bundle.current_a, dtype=float) if bundle.current_a is not None else None
    cells = max(1, int(thresholds.battery_cells))

    findings: list[Finding] = []

    for seg in segments:
        mask = (ts >= seg.start_s) & (ts <= seg.end_s)
        if np.sum(mask) < 5:
            continue
        t_seg = ts[mask]
        v_seg = volts[mask]
        v_cell = v_seg / cells

        min_idx = int(np.argmin(v_cell))
        min_cell_v = float(v_cell[min_idx])
        min_t = float(t_seg[min_idx])

        if min_cell_v <= thresholds.cell_warn_v:
            is_crit = min_cell_v <= thresholds.cell_crit_v
            sev = Severity.CRITICAL if is_crit else Severity.WARNING
            thresh = thresholds.cell_crit_v if is_crit else thresholds.cell_warn_v
            sag_mask = v_cell <= thresholds.cell_warn_v
            t_start = float(t_seg[sag_mask][0])
            t_end = float(t_seg[sag_mask][-1])

            findings.append(
                Finding(
                    rule_id="FC-BAT-001",
                    title="Battery Under-Load Voltage Sag",
                    subsystem="Battery / Power",
                    severity=sev,
                    start_s=t_start,
                    end_s=t_end,
                    peak_value=min_cell_v,
                    threshold=thresh,
                    unit="V/cell",
                    summary=(
                        f"Minimum pack voltage dropped to {float(v_seg[min_idx]):.2f} V "
                        f"({min_cell_v:.2f} V/cell across {cells}S) at {min_t:.1f}s."
                    ),
                    evidence={
                        "segment": seg.index,
                        "min_pack_voltage_v": round(float(v_seg[min_idx]), 3),
                        "min_cell_voltage_v": round(min_cell_v, 3),
                        "cells": cells,
                    },
                    remediation="Verify battery state-of-charge before launch, lower failsafe thresholds or mission cruise current, and retire aged high-sag packs.",
                )
            )

        # Estimate DC internal resistance R_i = dV / dI across rapid current transients
        if amps is not None and len(amps) == len(ts):
            i_seg = amps[mask]
            ri_samples: list[tuple[float, float]] = []
            lookahead = 5
            for idx in range(len(t_seg) - lookahead):
                di = float(i_seg[idx + lookahead] - i_seg[idx])
                dv = float(v_seg[idx] - v_seg[idx + lookahead])
                dt_step = float(t_seg[idx + lookahead] - t_seg[idx])
                if di >= thresholds.current_step_min_a and dv > 0 and 0.05 <= dt_step <= 1.5:
                    ri_samples.append((float(t_seg[idx + lookahead]), dv / di))

            if ri_samples:
                ri_vals = np.array([r for _, r in ri_samples], dtype=float)
                est_ri = float(np.percentile(ri_vals, 75))
                peak_t = ri_samples[int(np.argmax(ri_vals))][0]
                if est_ri >= thresholds.internal_res_warn_ohm:
                    is_crit = est_ri >= thresholds.internal_res_crit_ohm
                    sev = Severity.CRITICAL if is_crit else Severity.WARNING
                    thresh = thresholds.internal_res_crit_ohm if is_crit else thresholds.internal_res_warn_ohm

                    findings.append(
                        Finding(
                            rule_id="FC-BAT-001",
                            title="Elevated Battery DC Internal Resistance",
                            subsystem="Battery / Power",
                            severity=sev,
                            start_s=seg.start_s,
                            end_s=seg.end_s,
                            peak_value=est_ri * 1000.0,
                            threshold=thresh * 1000.0,
                            unit="mOhm",
                            summary=(
                                f"Estimated pack DC internal resistance is {est_ri * 1000.0:.1f} mOhm "
                                f"({est_ri * 1000.0 / cells:.1f} mOhm/cell)."
                            ),
                            evidence={
                                "segment": seg.index,
                                "estimated_pack_ri_mohm": round(est_ri * 1000.0, 2),
                                "estimated_cell_ri_mohm": round(est_ri * 1000.0 / cells, 2),
                                "transient_samples": len(ri_samples),
                                "peak_transient_ts": round(peak_t, 2),
                            },
                            remediation="Inspect XT60/XT90 power connectors for oxidation/heat damage and measure cell IR on a dedicated charger before next flight.",
                        )
                    )

    return findings
