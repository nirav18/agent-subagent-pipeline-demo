"""remedy collector: change management. Find historical CRQs in the window that
touch the scoped devices/datacenter and could explain an outage or incident.

Usage:
  python -m pipeline.collectors.remedy --devices cor-east-2b,dst-east-2a --datacenter DC-EAST-2 --window PT24H
"""

from __future__ import annotations

from pipeline.common import (
    SourceReport,
    base_arg_parser,
    fetch,
    parse_devices,
    write_artifact,
)


def main() -> None:
    args = base_arg_parser("Change-management CRQ correlation").parse_args()
    scope = set(parse_devices(args.devices))

    data = fetch("remedy", "/changes", "changes.json", {"window": args.window, "datacenter": args.datacenter})
    changes = data.get("changes", [])

    def relevant(c: dict) -> bool:
        if args.datacenter and c.get("datacenter") != args.datacenter:
            return False
        if scope and not (scope & set(c.get("affected_ci", []))):
            return False
        return True

    hits = [c for c in changes if relevant(c)]
    hits.sort(key=lambda c: c.get("actual_start") or c.get("scheduled_start", ""))
    artifact = write_artifact("remedy", {"changes": hits})

    findings = [
        f"{c['crq']} [{c['status']}/{c.get('risk')} risk] {c['summary']} "
        f"(CI={','.join(c.get('affected_ci', []))}, start={c.get('actual_start') or c.get('scheduled_start')})"
        for c in hits
    ]
    implemented = [c for c in hits if c.get("status") == "Implemented"]

    report = SourceReport(
        source="remedy",
        status="degraded" if implemented else ("ok" if hits else "no_data"),
        window=args.window,
        summary=(
            f"{len(hits)} in-scope changes ({len(implemented)} implemented). "
            + (f"Prime suspect: {implemented[0]['crq']} on {','.join(implemented[0].get('affected_ci', []))}." if implemented else "No implemented changes in scope.")
        ),
        key_findings=findings,
        entities=[
            {"id": c["crq"], "type": "change", "status": c["status"], "ci": c.get("affected_ci", []),
             "start": c.get("actual_start") or c.get("scheduled_start")}
            for c in hits
        ],
        metrics={"in_scope": len(hits), "implemented": len(implemented)},
        artifact=artifact,
        correlate_hints=[
            "A change whose actual_start immediately precedes nnmi earliest first_seen on the same CI is the likely root cause.",
        ],
    )
    report.emit()


if __name__ == "__main__":
    main()
