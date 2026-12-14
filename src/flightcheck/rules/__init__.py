"""Diagnostic rules registry for flightcheck."""

from flightcheck.rules.actuators import check_actuators
from flightcheck.rules.battery import check_battery
from flightcheck.rules.compass import check_compass
from flightcheck.rules.ekf import check_ekf
from flightcheck.rules.vibration import check_vibration

ALL_RULES = [
    ("FC-VIB-001", "IMU Vibration & Harmonic Resonance", check_vibration),
    ("FC-MAG-001", "Compass-Throttle Electromagnetic Coupling", check_compass),
    ("FC-EKF-001", "EKF Innovation Divergence & Sensor Cross-Check", check_ekf),
    ("FC-BAT-001", "Battery Voltage Sag & Internal Resistance", check_battery),
    ("FC-ACT-001", "Actuator Saturation & Thrust Asymmetry", check_actuators),
]

__all__ = [
    "ALL_RULES",
    "check_vibration",
    "check_compass",
    "check_ekf",
    "check_battery",
    "check_actuators",
]
