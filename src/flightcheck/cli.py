"""Command-line interface for flightcheck."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from flightcheck import __version__
from flightcheck.engine import DiagnosticEngine
from flightcheck.loaders import generate_synthetic_flight, load_telemetry
from flightcheck.models import FlightThresholds, Severity
from flightcheck.reporters import render_json, render_markdown
from flightcheck.rules import ALL_RULES


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flightcheck",
        description="Automated post-flight root-cause diagnostics and incident reporting for UAV flight logs.",
    )
    parser.add_argument("--version", action="version", version=f"flightcheck {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    # analyze
    p_an = sub.add_parser("analyze", help="Analyze a flight log (Parquet, JSON, or CSV) and emit incident reports.")
    p_an.add_argument("path", help="Path to Parquet directory/file, JSON, or CSV telemetry log")
    p_an.add_argument("--flight-id", help="Override flight identifier")
    p_an.add_argument("--cells", type=int, default=4, help="Battery series cell count (default: 4)")
    p_an.add_argument("--json", dest="json_out", help="Write structured JSON incident report to file")
    p_an.add_argument("--md", dest="md_out", help="Write Markdown incident summary to file")
    p_an.add_argument(
        "--fail-on",
        choices=["none", "warning", "critical"],
        default="none",
        help="Return exit code 2 if findings meet or exceed severity (default: none)",
    )

    # demo
    p_demo = sub.add_parser("demo", help="Generate a synthetic flight telemetry JSON file for testing.")
    p_demo.add_argument(
        "--fault",
        default="vibration",
        choices=["healthy", "vibration", "compass", "ekf", "battery", "actuator"],
        help="Fault signature to inject (default: vibration)",
    )
    p_demo.add_argument("-o", "--out", required=True, help="Output JSON file path")

    # rules
    sub.add_parser("rules", help="List built-in diagnostic rules.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "analyze":
            bundle = load_telemetry(args.path, flight_id=args.flight_id)
            thresholds = FlightThresholds(battery_cells=args.cells)
            engine = DiagnosticEngine(thresholds=thresholds)
            report = engine.analyze(bundle)

            json_text = render_json(report)
            md_text = render_markdown(report)

            if args.json_out:
                out_j = Path(args.json_out)
                out_j.parent.mkdir(parents=True, exist_ok=True)
                out_j.write_text(json_text, encoding="utf-8")

            if args.md_out:
                out_m = Path(args.md_out)
                out_m.parent.mkdir(parents=True, exist_ok=True)
                out_m.write_text(md_text, encoding="utf-8")

            if not args.json_out and not args.md_out:
                sys.stdout.write(md_text)
            else:
                print(
                    f"[{report.status}] {report.flight_id}: {len(report.findings)} finding(s) across {len(report.segments)} segment(s)"
                )

            if args.fail_on == "critical" and report.max_severity == Severity.CRITICAL:
                return 2
            if args.fail_on == "warning" and report.max_severity in (Severity.WARNING, Severity.CRITICAL):
                return 2
            return 0

        if args.command == "demo":
            bundle = generate_synthetic_flight(fault=args.fault, flight_id=f"demo-{args.fault}")
            payload = {
                "flight_id": bundle.flight_id,
                "metadata": bundle.metadata,
                "telemetry": {
                    "timestamp_s": bundle.status_ts.tolist(),
                    "armed": bundle.armed.tolist(),
                    "in_air": bundle.in_air.tolist(),
                    "acc_x": bundle.acc_x.tolist(),
                    "acc_y": bundle.acc_y.tolist(),
                    "acc_z": bundle.acc_z.tolist(),
                    "mag_x": bundle.mag_x.tolist(),
                    "mag_y": bundle.mag_y.tolist(),
                    "mag_z": bundle.mag_z.tolist(),
                    "throttle": bundle.throttle.tolist(),
                    "motor_1": bundle.motors[:, 0].tolist(),
                    "motor_2": bundle.motors[:, 1].tolist(),
                    "motor_3": bundle.motors[:, 2].tolist(),
                    "motor_4": bundle.motors[:, 3].tolist(),
                    "vel_test_ratio": bundle.vel_test_ratio.tolist(),
                    "pos_test_ratio": bundle.pos_test_ratio.tolist(),
                    "hgt_test_ratio": bundle.hgt_test_ratio.tolist(),
                    "mag_test_ratio": bundle.mag_test_ratio.tolist(),
                    "gps_hdop": bundle.gps_hdop.tolist(),
                    "gps_sats": bundle.gps_sats.tolist(),
                    "voltage_v": bundle.voltage_v.tolist(),
                    "current_a": bundle.current_a.tolist(),
                },
            }
            out_path = Path(args.out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(payload), encoding="utf-8")
            print(f"Generated synthetic {args.fault} flight log -> {out_path}")
            return 0

        if args.command == "rules":
            for rule_id, desc, _ in ALL_RULES:
                print(f"{rule_id:<14} {desc}")
            return 0

    except (FileNotFoundError, ValueError, ImportError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
