# flightcheck

**Automated post-flight root-cause diagnostics and incident reporting for UAV flight logs.**

`flightcheck` ingests normalized UAV telemetry (Apache Parquet directories/files emitted by [Meala](https://meala.dev) or structured JSON/CSV flight logs), segments active airborne flight windows, runs deterministic signal-processing and physics-based health checks, and emits structured **JSON** and **Markdown** incident summaries with exact timestamps and suspect subsystems.

Part of the [Meala](https://meala.dev) open-source UAV engineering ecosystem (`mealadev`).

---

## Diagnostic Coverage

| Rule ID | Subsystem | What It Detects | Method |
| :--- | :--- | :--- | :--- |
| `FC-VIB-001` | `IMU / Airframe` | Excessive vibration RMS & narrowband motor/prop resonance | Rolling Z-axis acceleration RMS + Welch FFT spectral peak concentration |
| `FC-MAG-001` | `Magnetometer / Power` | Electromagnetic compass interference coupled to motor throttle | Uniform 10 Hz resampling + Pearson correlation $r(\|B\|, \text{throttle})$ & field swing $\Delta \|B\| / \|B\|_0$ |
| `FC-EKF-001` | `EKF / State Estimation` | Velocity, position, altitude, or heading innovation divergence | Sustained innovation test ratio threshold checks + cross-correlation with GPS `hdop` / `num_sats` |
| `FC-BAT-001` | `Battery / Power` | Under-load per-cell voltage sag & high DC internal resistance | Loaded minimum cell voltage + high-current transient $R_i = \Delta V / \Delta I$ estimation |
| `FC-ACT-001` | `Actuators / Propulsion` | Motor saturation & diagonal thrust asymmetry | Sustained high-throttle saturation duration + opposing motor pair output delta |

---

## Installation

```bash
# Core engine (NumPy only; supports JSON & CSV telemetry)
pip install flightcheck

# With Apache Parquet support (for Meala normalized flight datasets)
pip install "flightcheck[parquet]"
```

Or from source:

```bash
git clone https://github.com/mealadev/flightcheck.git
cd flightcheck
pip install -e ".[parquet]"
```

---

## Quick Start

### 1. Run Diagnostics via CLI

```bash
# Analyze a Meala Parquet flight directory or JSON/CSV telemetry log
flightcheck analyze flight_042.parquet --cells 6 --md report.md --json report.json

# Generate a synthetic anomalous flight log to test the full pipeline end-to-end
flightcheck demo --fault compass --out sample_flight.json
flightcheck analyze sample_flight.json --cells 4

# List all built-in diagnostic rules and default thresholds
flightcheck rules
```

### 2. Run Programmatically in Python

```python
from flightcheck import DiagnosticEngine, FlightThresholds, load_telemetry
from flightcheck.reporters import render_json, render_markdown

bundle = load_telemetry("flight_042.parquet")
engine = DiagnosticEngine(thresholds=FlightThresholds(battery_cells=6))
report = engine.analyze(bundle, flight_id="flight_042")

print(render_markdown(report))
```

---

## Telemetry Input Schema

`flightcheck` accepts:
1. **Meala Parquet Flight Bundles** (a directory containing `imu.parquet`, `battery.parquet`, `magnetometer.parquet`, `ekf.parquet`, `actuators.parquet`, `gps.parquet`, `status.parquet`, or a single flat `.parquet` table).
2. **Normalized JSON / CSV Logs** with timestamped columns (`timestamp_s`, `armed`, `in_air`, `acc_x`, `acc_y`, `acc_z`, `mag_x`, `mag_y`, `mag_z`, `throttle`, `voltage_v`, `current_a`, `vel_test_ratio`, `pos_test_ratio`, `hgt_test_ratio`, `mag_test_ratio`, `gps_hdop`, `gps_sats`, `motor_1..4`).

Only active airborne segments (`armed == 1` and `in_air == 1`) are evaluated by default so bench power-ups and pre-arm checks never produce false positives.

---

## GitHub Actions / Post-Ingestion CI

Use `flightcheck` as an automated gate in telemetry pipelines (`--fail-on critical` exits with code `2` when critical faults are detected):

```bash
flightcheck analyze ./ingested/flight_042.parquet \
  --cells 6 \
  --json ./reports/flight_042.json \
  --md ./reports/flight_042.md \
  --fail-on critical
```

---

## License

Apache-2.0 — see [LICENSE](LICENSE).
