"""FC-VIB-001: Rolling vibration RMS and FFT spectral harmonic detector."""

from __future__ import annotations

import numpy as np

from flightcheck.models import Finding, FlightSegment, FlightThresholds, Severity, TelemetryBundle


def check_vibration(
    bundle: TelemetryBundle,
    segments: list[FlightSegment],
    thresholds: FlightThresholds,
) -> list[Finding]:
    if bundle.imu_ts is None or bundle.acc_z is None or len(bundle.imu_ts) < 32:
        return []

    ts = np.asarray(bundle.imu_ts, dtype=float)
    az = np.asarray(bundle.acc_z, dtype=float)
    findings: list[Finding] = []

    dt = float(np.median(np.diff(ts)))
    if dt <= 0:
        return []
    fs = 1.0 / dt

    for seg in segments:
        mask = (ts >= seg.start_s) & (ts <= seg.end_s)
        t_seg = ts[mask]
        z_seg = az[mask]
        if len(t_seg) < 32:
            continue

        # Remove gravity/mean bias per flight segment before computing dynamic vibration RMS
        z_ac = z_seg - np.mean(z_seg)
        win_samples = max(16, int(round(2.0 * fs)))
        step = max(1, win_samples // 2)

        peak_rms = 0.0
        peak_start = seg.start_s
        peak_end = seg.end_s
        peak_freq_hz = 0.0
        peak_spectral_ratio = 0.0
        exceed_intervals: list[tuple[float, float]] = []

        for start_idx in range(0, len(z_ac) - win_samples + 1, step):
            chunk = z_ac[start_idx : start_idx + win_samples]
            rms = float(np.sqrt(np.mean(chunk ** 2)))

            # Hann-windowed FFT to detect narrowband rotor/prop imbalance harmonics
            win = np.hanning(len(chunk))
            spectrum = np.abs(np.fft.rfft(chunk * win)) ** 2
            freqs = np.fft.rfft(chunk).shape[0]
            freq_axis = np.fft.rfftfreq(len(chunk), d=dt)

            # Ignore < 10 Hz rigid-body maneuvering band
            vib_band = freq_axis >= 10.0
            if np.any(vib_band) and np.sum(spectrum[vib_band]) > 1e-9:
                band_spec = spectrum[vib_band]
                band_freqs = freq_axis[vib_band]
                max_bin = int(np.argmax(band_spec))
                ratio = float(band_spec[max_bin] / np.sum(band_spec))
                dom_freq = float(band_freqs[max_bin])
            else:
                ratio = 0.0
                dom_freq = 0.0

            w_t0 = float(t_seg[start_idx])
            w_t1 = float(t_seg[min(len(t_seg) - 1, start_idx + win_samples - 1)])

            if rms > peak_rms:
                peak_rms = rms
                peak_start = w_t0
                peak_end = w_t1
                peak_freq_hz = dom_freq
                peak_spectral_ratio = ratio

            if rms >= thresholds.vibe_rms_warn:
                exceed_intervals.append((w_t0, w_t1))

        if peak_rms >= thresholds.vibe_rms_warn:
            is_crit = peak_rms >= thresholds.vibe_rms_crit
            sev = Severity.CRITICAL if is_crit else Severity.WARNING
            thresh = thresholds.vibe_rms_crit if is_crit else thresholds.vibe_rms_warn
            first_t = exceed_intervals[0][0] if exceed_intervals else peak_start
            last_t = exceed_intervals[-1][1] if exceed_intervals else peak_end

            harmonic_note = (
                f" with narrowband harmonic peak at {peak_freq_hz:.1f} Hz ({peak_spectral_ratio * 100:.0f}% band energy)"
                if peak_spectral_ratio >= thresholds.vibe_fft_peak_ratio_warn and peak_freq_hz > 0
                else ""
            )
            findings.append(
                Finding(
                    rule_id="FC-VIB-001",
                    title="Excessive Airframe Vibration",
                    subsystem="IMU / Airframe",
                    severity=sev,
                    start_s=first_t,
                    end_s=last_t,
                    peak_value=peak_rms,
                    threshold=thresh,
                    unit="m/s^2 RMS",
                    summary=f"Z-axis vibration reached {peak_rms:.2f} m/s^2 RMS{harmonic_note}.",
                    evidence={
                        "segment": seg.index,
                        "peak_rms_ms2": round(peak_rms, 3),
                        "dominant_freq_hz": round(peak_freq_hz, 2),
                        "spectral_concentration": round(peak_spectral_ratio, 3),
                        "sample_rate_hz": round(fs, 1),
                    },
                    remediation="Inspect propellers for chips/imbalance, check motor bell bearings and loose frame fasteners, and verify FC vibration isolation dampers.",
                )
            )

    return findings
