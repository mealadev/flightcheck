"""Human-readable Markdown post-flight incident summary emitter."""

from __future__ import annotations

from flightcheck.models import IncidentReport


def _fmt_ts(seconds: float) -> str:
    mins = int(seconds // 60)
    rem = seconds - mins * 60
    return f"{mins:02d}:{rem:04.1f}"


def render_markdown(report: IncidentReport) -> str:
    d = report.to_dict()
    counts = d["summary_counts"]
    lines = [
        f"# Post-Flight Diagnostic Report: `{report.flight_id}`",
        "",
        f"- **Overall Status:** `{report.status}`",
        f"- **Findings:** {counts['critical']} critical, {counts['warning']} warning, {counts['info']} info",
        f"- **Airborne Segments:** {len(report.segments)}",
        f"- **Rules Executed:** `{', '.join(report.rules_executed)}`",
        "",
    ]

    if report.segments:
        lines.append("## Airborne Segments")
        lines.append("")
        lines.append("| Segment | Start | End | Duration |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for seg in report.segments:
            lines.append(
                f"| #{seg.index} | `{_fmt_ts(seg.start_s)}` ({seg.start_s:.1f}s) | "
                f"`{_fmt_ts(seg.end_s)}` ({seg.end_s:.1f}s) | {seg.duration_s:.1f}s |"
            )
        lines.append("")

    if not report.findings:
        lines.append("## Findings")
        lines.append("")
        lines.append("No anomalies or threshold violations detected during airborne segments.")
        return "\n".join(lines) + "\n"

    lines.append("## Incident Findings")
    lines.append("")
    lines.append("| Severity | Rule | Subsystem | Window | Peak vs. Threshold | Summary |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    for f in report.findings:
        win = f"`{_fmt_ts(f.start_s)}`–`{_fmt_ts(f.end_s)}`"
        metric = f"{f.peak_value:.2f} / {f.threshold:.2f} {f.unit}"
        lines.append(
            f"| **{f.severity.value.upper()}** | `{f.rule_id}` | {f.subsystem} | {win} | {metric} | {f.summary} |"
        )

    lines.append("")
    lines.append("## Recommended Actions")
    lines.append("")
    for idx, f in enumerate(report.findings, start=1):
        lines.append(f"{idx}. **[{f.rule_id}] {f.title} (`{_fmt_ts(f.start_s)}`–`{_fmt_ts(f.end_s)}`):** {f.remediation}")

    return "\n".join(lines) + "\n"
