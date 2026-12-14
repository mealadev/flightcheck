# Changelog

All notable changes to `flightcheck` will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-13

### Added
- Airborne flight segmentation engine (`armed` & `in_air` window extraction) to prevent pre-arm and bench false positives.
- Deterministic post-flight diagnostic rule suite:
  - `FC-VIB-001`: Rolling Z-axis vibration RMS and FFT spectral harmonic peak concentration detector.
  - `FC-MAG-001`: Uniform-grid magnetometer norm vs. motor throttle Pearson correlation and magnetic swing detector.
  - `FC-EKF-001`: EKF velocity, position, altitude, and heading innovation test-ratio divergence analyzer with GPS dilution cross-correlation.
  - `FC-BAT-001`: Under-load per-cell voltage sag and transient DC internal resistance ($R_i = \Delta V / \Delta I$) estimator.
  - `FC-ACT-001`: Sustained motor output saturation and diagonal thrust asymmetry detector.
- Telemetry loaders supporting Apache Parquet (Meala multi-table directories and flat `.parquet` files), CSV, and JSON.
- Structured JSON (`render_json`) and Markdown (`render_markdown`) incident report generators with `MM:SS.s` timestamps and remediation guidance.
- Synthetic flight telemetry generator (`flightcheck demo`) for reproducible fault testing (`healthy`, `vibration`, `compass`, `ekf`, `battery`, `actuator`).
