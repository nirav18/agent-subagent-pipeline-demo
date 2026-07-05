"""nnmi collector: network device faults / incidents for the scoped devices.

Usage:
  python -m pipeline.collectors.nnmi --devices cor-east-2b,dst-east-2a --window PT6H
"""

from __future__ import annotations

from pipeline.common import (
    SourceReport,
    base_arg_parser,
    fetch,
    parse_devices,
    write_artifact,
)

_SEV_RANK = {"critical": 4, "major": 3, "minor": 2, "warning": 1, "info": 0}


def main() -> None:
    args = base_arg_parser("Network fault / incident lookup").parse_args()
    scope = set(parse_devices(args.devices))

    data = fetch("nnmi", "/incidents", "incidents.json", {"window": args.window})
    incidents = data.get("incidents", [])
    if scope:
        incidents = [i for i in incidents if i.get("node") in scope]
    incidents.sort(key=lambda i: _SEV_RANK.get(i.get("severity", "info"), 0), reverse=True)
    artifact = write_artifact("nnmi", {"incidents": incidents})

    by_sev: dict[str, int] = {}
    for i in incidents:
        by_sev[i["severity"]] = by_sev.get(i["severity"], 0) + 1
    worst = incidents[0] if incidents else None
    earliest = min((i.get("first_seen", "") for i in incidents), default="")

    status = "degraded" if any(i["severity"] in ("critical", "major") for i in incidents) else "ok"
    report = SourceReport(
        source="nnmi",
        status=status if incidents else "no_data",
        window=args.window,
        summary=(
            f"{len(incidents)} open incidents ({by_sev}). "
            + (f"Worst: {worst['severity']} on {worst['node']} — {worst['message']}." if worst else "No faults.")
        ),
        key_findings=[
            f"[{i['severity']}] {i['node']} {i.get('interface','')} — {i['message']} (first {i['first_seen']})"
            for i in incidents[:6]
        ],
        entities=[
            {"id": i["node"], "type": "fault", "severity": i["severity"], "first_seen": i["first_seen"]}
            for i in incidents
        ],
        metrics={"count": len(incidents), "by_severity": by_sev, "earliest_first_seen": earliest},
        artifact=artifact,
        correlate_hints=[
            f"Earliest fault at {earliest} — compare against remedy change actual_start times.",
        ],
    )
    report.emit()


if __name__ == "__main__":
    main()
