"""Loaders for Meala Parquet bundles, flat Parquet files, CSV, and JSON telemetry."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import numpy as np

from flightcheck.models import TelemetryBundle


def _col(mapping: dict[str, list[float] | np.ndarray], *names: str) -> np.ndarray | None:
    for n in names:
        if n in mapping and mapping[n] is not None and len(mapping[n]) > 0:
            return np.asarray(mapping[n], dtype=float)
    return None


def _bundle_from_flat_columns(cols: dict[str, Any], flight_id: str, metadata: dict[str, Any] | None = None) -> TelemetryBundle:
    ts = _col(cols, "timestamp_s", "time_s", "t", "timestamp")
    motor_cols = []
    for idx in range(1, 9):
        m = _col(cols, f"motor_{idx}", f"actuator_{idx}", f"rcout_{idx}")
        if m is not None:
            motor_cols.append(m)
    motors = np.column_stack(motor_cols) if motor_cols else None

    return TelemetryBundle(
        flight_id=flight_id,
        metadata=metadata or {},
        status_ts=ts,
        armed=_col(cols, "armed"),
        in_air=_col(cols, "in_air", "landed_state_in_air"),
        imu_ts=_col(cols, "imu_ts") if _col(cols, "imu_ts") is not None else ts,
        acc_x=_col(cols, "acc_x", "ax"),
        acc_y=_col(cols, "acc_y", "ay"),
        acc_z=_col(cols, "acc_z", "az"),
        mag_ts=_col(cols, "mag_ts") if _col(cols, "mag_ts") is not None else ts,
        mag_x=_col(cols, "mag_x", "mx"),
        mag_y=_col(cols, "mag_y", "my"),
        mag_z=_col(cols, "mag_z", "mz"),
        actuator_ts=_col(cols, "actuator_ts") if _col(cols, "actuator_ts") is not None else ts,
        throttle=_col(cols, "throttle", "thr"),
        motors=motors,
        ekf_ts=_col(cols, "ekf_ts") if _col(cols, "ekf_ts") is not None else ts,
        vel_test_ratio=_col(cols, "vel_test_ratio", "ekf_vel_ratio"),
        pos_test_ratio=_col(cols, "pos_test_ratio", "ekf_pos_ratio"),
        hgt_test_ratio=_col(cols, "hgt_test_ratio", "ekf_hgt_ratio"),
        mag_test_ratio=_col(cols, "mag_test_ratio", "ekf_mag_ratio"),
        gps_ts=_col(cols, "gps_ts") if _col(cols, "gps_ts") is not None else ts,
        gps_hdop=_col(cols, "gps_hdop", "hdop"),
        gps_sats=_col(cols, "gps_sats", "num_sats", "satellites_used"),
        batt_ts=_col(cols, "batt_ts") if _col(cols, "batt_ts") is not None else ts,
        voltage_v=_col(cols, "voltage_v", "battery_v", "volt"),
        current_a=_col(cols, "current_a", "battery_a", "curr"),
    )


def _read_parquet_table(path: Path) -> dict[str, np.ndarray]:
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ImportError(
            "Reading Parquet files requires 'pyarrow'. Install with: pip install 'flightcheck[parquet]'"
        ) from exc

    table = pq.read_table(path)
    return {name: table[name].to_numpy(zero_copy_only=False) for name in table.column_names}


def load_telemetry(path: str | Path, flight_id: str | None = None) -> TelemetryBundle:
    p = Path(path).resolve()
    if not p.exists():
        raise FileNotFoundError(f"Telemetry path not found: {p}")

    fid = flight_id or p.stem

    # Case 1: Meala multi-table Parquet directory
    if p.is_dir():
        bundle = TelemetryBundle(flight_id=fid)
        meta_file = p / "metadata.json"
        if meta_file.is_file():
            bundle.metadata = json.loads(meta_file.read_text(encoding="utf-8"))

        if (p / "status.parquet").is_file():
            c = _read_parquet_table(p / "status.parquet")
            bundle.status_ts = _col(c, "timestamp_s", "time_s")
            bundle.armed = _col(c, "armed")
            bundle.in_air = _col(c, "in_air")

        if (p / "imu.parquet").is_file():
            c = _read_parquet_table(p / "imu.parquet")
            bundle.imu_ts = _col(c, "timestamp_s", "time_s")
            bundle.acc_x = _col(c, "acc_x", "ax")
            bundle.acc_y = _col(c, "acc_y", "ay")
            bundle.acc_z = _col(c, "acc_z", "az")

        if (p / "magnetometer.parquet").is_file():
            c = _read_parquet_table(p / "magnetometer.parquet")
            bundle.mag_ts = _col(c, "timestamp_s", "time_s")
            bundle.mag_x = _col(c, "mag_x", "mx")
            bundle.mag_y = _col(c, "mag_y", "my")
            bundle.mag_z = _col(c, "mag_z", "mz")

        if (p / "actuators.parquet").is_file():
            c = _read_parquet_table(p / "actuators.parquet")
            bundle.actuator_ts = _col(c, "timestamp_s", "time_s")
            bundle.throttle = _col(c, "throttle", "thr")
            m_cols = [_col(c, f"motor_{i}") for i in range(1, 9)]
            valid_m = [m for m in m_cols if m is not None]
            if valid_m:
                bundle.motors = np.column_stack(valid_m)

        if (p / "ekf.parquet").is_file():
            c = _read_parquet_table(p / "ekf.parquet")
            bundle.ekf_ts = _col(c, "timestamp_s", "time_s")
            bundle.vel_test_ratio = _col(c, "vel_test_ratio")
            bundle.pos_test_ratio = _col(c, "pos_test_ratio")
            bundle.hgt_test_ratio = _col(c, "hgt_test_ratio")
            bundle.mag_test_ratio = _col(c, "mag_test_ratio")

        if (p / "gps.parquet").is_file():
            c = _read_parquet_table(p / "gps.parquet")
            bundle.gps_ts = _col(c, "timestamp_s", "time_s")
            bundle.gps_hdop = _col(c, "gps_hdop", "hdop")
            bundle.gps_sats = _col(c, "gps_sats", "num_sats")

        if (p / "battery.parquet").is_file():
            c = _read_parquet_table(p / "battery.parquet")
            bundle.batt_ts = _col(c, "timestamp_s", "time_s")
            bundle.voltage_v = _col(c, "voltage_v", "volt")
            bundle.current_a = _col(c, "current_a", "curr")

        return bundle

    suffix = p.suffix.lower()
    if suffix == ".parquet":
        cols = _read_parquet_table(p)
        return _bundle_from_flat_columns(cols, flight_id=fid)

    if suffix == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        meta = raw.get("metadata", {})
        series = raw.get("telemetry", raw)
        cols = {k: np.asarray(v, dtype=float) for k, v in series.items() if isinstance(v, list)}
        return _bundle_from_flat_columns(cols, flight_id=raw.get("flight_id", fid), metadata=meta)

    if suffix == ".csv":
        rows: dict[str, list[float]] = {}
        with p.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                for k, v in row.items():
                    if v is None or v == "":
                        continue
                    rows.setdefault(k, []).append(float(v))
        return _bundle_from_flat_columns(rows, flight_id=fid)

    raise ValueError(f"Unsupported telemetry file format: {p.suffix}")


def generate_synthetic_flight(fault: str = "healthy", flight_id: str = "demo-flight") -> TelemetryBundle:
    """Generate a deterministic 60s synthetic flight log (10s ground + 40s airborne + 10s ground)."""
    rng = np.random.default_rng(42)
    fs = 100.0
    ts = np.arange(0.0, 60.0, 1.0 / fs)
    n = len(ts)

    armed = ((ts >= 5.0) & (ts <= 55.0)).astype(float)
    in_air = ((ts >= 10.0) & (ts <= 50.0)).astype(float)

    # Baseline IMU
    acc_x = rng.normal(0.0, 0.8, n)
    acc_y = rng.normal(0.0, 0.8, n)
    acc_z = -9.81 + rng.normal(0.0, 1.5, n)

    # Baseline throttle & 4 motors
    throttle = np.where(in_air > 0.5, 0.52 + 0.08 * np.sin(2 * np.pi * 0.08 * ts), 0.0)
    motors = np.column_stack([throttle + rng.normal(0.0, 0.01, n) for _ in range(4)])

    # Baseline magnetometer
    mag_x = 0.22 + rng.normal(0.0, 0.003, n)
    mag_y = -0.04 + rng.normal(0.0, 0.003, n)
    mag_z = 0.41 + rng.normal(0.0, 0.003, n)

    # Baseline EKF & GPS
    vel_ratio = rng.uniform(0.05, 0.18, n)
    pos_ratio = rng.uniform(0.04, 0.15, n)
    hgt_ratio = rng.uniform(0.05, 0.16, n)
    mag_ratio = rng.uniform(0.04, 0.14, n)
    gps_hdop = np.full(n, 0.95)
    gps_sats = np.full(n, 14.0)

    # Baseline 4S battery
    current_a = np.where(in_air > 0.5, 18.0 + 6.0 * np.sin(2 * np.pi * 0.08 * ts), 1.2)
    voltage_v = 16.4 - 0.015 * ts - 0.025 * current_a

    fault_norm = fault.lower()
    if fault_norm == "vibration":
        burst = (ts >= 20.0) & (ts <= 34.0)
        acc_z[burst] += 42.0 * np.sin(2 * np.pi * 38.0 * ts[burst])
    elif fault_norm == "compass":
        air = in_air > 0.5
        mag_x[air] += 0.28 * throttle[air]
        mag_z[air] += 0.35 * throttle[air]
    elif fault_norm == "ekf":
        glitch = (ts >= 25.0) & (ts <= 31.0)
        vel_ratio[glitch] = 1.45
        pos_ratio[glitch] = 1.25
        gps_hdop[glitch] = 3.8
        gps_sats[glitch] = 5.0
    elif fault_norm == "battery":
        sag = (ts >= 30.0) & (ts <= 36.0)
        current_a[sag] = 48.0
        voltage_v[sag] = 12.6  # 3.15V/cell on 4S
    elif fault_norm == "actuator":
        sat = (ts >= 22.0) & (ts <= 28.0)
        motors[sat, 2] = 0.96
    elif fault_norm != "healthy":
        raise ValueError(f"Unknown demo fault profile {fault!r}.")

    return TelemetryBundle(
        flight_id=flight_id,
        metadata={"synthetic_fault": fault_norm, "sample_rate_hz": fs},
        status_ts=ts,
        armed=armed,
        in_air=in_air,
        imu_ts=ts,
        acc_x=acc_x,
        acc_y=acc_y,
        acc_z=acc_z,
        mag_ts=ts,
        mag_x=mag_x,
        mag_y=mag_y,
        mag_z=mag_z,
        actuator_ts=ts,
        throttle=throttle,
        motors=motors,
        ekf_ts=ts,
        vel_test_ratio=vel_ratio,
        pos_test_ratio=pos_ratio,
        hgt_test_ratio=hgt_ratio,
        mag_test_ratio=mag_ratio,
        gps_ts=ts,
        gps_hdop=gps_hdop,
        gps_sats=gps_sats,
        batt_ts=ts,
        voltage_v=voltage_v,
        current_a=current_a,
    )
