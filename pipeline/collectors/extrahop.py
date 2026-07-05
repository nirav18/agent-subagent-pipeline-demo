"""extrahop collector: network drops and latency (L4/L7) for the application.

Usage:
  python -m pipeline.collectors.extrahop --app APP-4821 --window PT6H
"""

from __future__ import annotations

from pipeline.common import SourceReport, base_arg_parser, die, fetch, write_artifact


def main() -> None:
    args = base_arg_parser("Network drops & latency summary").parse_args()
    if not args.app:
        die("extrahop requires --app <APPLICATION_ID>")

    data = fetch("extrahop", f"/applications/{args.app}/l4", "l4.json", {"window": args.window})
    artifact = write_artifact("extrahop", data)

    flows = data.get("flows", [])
    findings = []
    peak_times = []
    for f in flows:
        peak_times.append(f.get("peak_time", ""))
        findings.append(
            f"{f['name']}: retrans {f['tcp_retransmit_rate_pct_baseline']}%->{f['tcp_retransmit_rate_pct_peak']}%, "
            f"rtt {f['rtt_ms_baseline']}ms->{f['rtt_ms_peak']}ms, drops {f['drops_baseline_pps']}->{f['drops_peak_pps']}pps "
            f"@ {f.get('peak_time')}"
        )
    l7 = data.get("l7", {})
    if l7:
        findings.append(
            f"HTTP 5xx: {l7.get('http_5xx_rate_pct_baseline')}%->{l7.get('http_5xx_rate_pct_peak')}% @ {l7.get('peak_time')}"
        )

    worst_rtt = max((f["rtt_ms_peak"] for f in flows), default=0)
    worst_retrans = max((f["tcp_retransmit_rate_pct_peak"] for f in flows), default=0)
    status = "degraded" if (worst_retrans >= 3 or worst_rtt >= 100) else "ok"

    report = SourceReport(
        source="extrahop",
        status=status,
        window=args.window,
        summary=(
            f"{len(flows)} flows analyzed; peak retransmit {worst_retrans}%, peak RTT {worst_rtt}ms, "
            f"5xx peak {l7.get('http_5xx_rate_pct_peak', 'n/a')}%."
        ),
        key_findings=findings,
        entities=[{"id": f["name"], "type": "flow", "peak_time": f.get("peak_time")} for f in flows],
        metrics={
            "peak_retransmit_pct": worst_retrans,
            "peak_rtt_ms": worst_rtt,
            "peak_5xx_pct": l7.get("http_5xx_rate_pct_peak"),
            "peak_times": [t for t in peak_times if t],
        },
        artifact=artifact,
        correlate_hints=[
            "Drops/retransmits downstream of a flapping core interface point to the transport layer, not the app.",
        ],
    )
    report.emit()


if __name__ == "__main__":
    main()
