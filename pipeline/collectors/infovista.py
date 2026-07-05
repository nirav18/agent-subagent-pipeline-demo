"""infovista collector: performance metrics (CPU, interface util, discards) for
the scoped devices, summarized as baseline-vs-peak anomalies.

Usage:
  python -m pipeline.collectors.infovista --devices cor-east-2b,dst-east-2a --window PT6H
"""

from __future__ import annotations

from pipeline.common import (
    SourceReport,
    base_arg_parser,
    fetch,
    parse_devices,
    write_artifact,
)


def _deviation(baseline: float, peak: float) -> float:
    if baseline == 0:
        return float("inf") if peak > 0 else 0.0
    return round((peak - baseline) / baseline * 100, 1)


def main() -> None:
    args = base_arg_parser("Performance metric anomaly summary").parse_args()
    scope = set(parse_devices(args.devices))

    data = fetch("infovista", "/metrics/summary", "metrics.json", {"window": args.window})
    series = data.get("series", [])
    if scope:
        series = [s for s in series if s.get("device") in scope]
    artifact = write_artifact("infovista", {"series": series})

    anomalies = []
    for s in series:
        dev = _deviation(s.get("baseline_avg", 0), s.get("peak", 0))
        if dev == float("inf") or abs(dev) >= 50:
            anomalies.append((s, dev))

    findings = []
    for s, dev in anomalies:
        dev_str = ">1000% (from 0)" if dev == float("inf") else f"{dev:+}%"
        findings.append(
            f"{s['device']} {s['metric']}: {s.get('baseline_avg')}->{s.get('peak')} {s.get('unit','')} "
            f"({dev_str}) @ {s.get('peak_time')}"
        )

    report = SourceReport(
        source="infovista",
        status="degraded" if anomalies else "ok",
        window=args.window,
        summary=f"{len(anomalies)} metric anomalies (>=50% deviation) across {len(series)} series.",
        key_findings=findings,
        entities=[{"id": s["device"], "type": "perf_anomaly", "metric": s["metric"]} for s, _ in anomalies],
        metrics={"anomaly_count": len(anomalies), "series_evaluated": len(series)},
        artifact=artifact,
        correlate_hints=[
            "Peak times cluster the incident onset — align with nnmi first_seen and extrahop peaks.",
        ],
    )
    report.emit()


if __name__ == "__main__":
    main()
