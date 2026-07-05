"""nautobot collector: SSoT device inventory/details for the scoped devices.

Usage:
  python -m pipeline.collectors.nautobot --devices cor-east-2b,dst-east-2a,lb-east-2a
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
    args = base_arg_parser("SSoT device inventory lookup").parse_args()
    scope = set(parse_devices(args.devices))

    data = fetch("nautobot", "/dcim/devices/", "devices.json", {"site": args.datacenter})
    results = data.get("results", [])
    if scope:
        results = [
            d for d in results
            if d["name"] in scope or d.get("primary_ip") in scope
        ]
    artifact = write_artifact("nautobot", {"results": results})

    versions = sorted({d.get("software_version", "?") for d in results})
    report = SourceReport(
        source="nautobot",
        status="ok" if results else "no_data",
        summary=f"Inventory for {len(results)} devices; software versions in scope: {', '.join(versions)}.",
        key_findings=[
            f"{d['name']}: role={d.get('role') or d.get('device_role')} "
            f"env={d.get('environment')} zone={d.get('zone')} "
            f"ip={d.get('primary_ip')} serial={d.get('serial')}"
            for d in results
        ],
        entities=[
            {
                "name": d["name"],
                "ip_address": d.get("primary_ip"),
                "serial": d.get("serial"),
                "environment": d.get("environment"),
                "zone": d.get("zone"),
                "location": d.get("location"),
                "network_group": d.get("network_group"),
                "code": d.get("code"),
                "fabric": d.get("fabric"),
                "class": d.get("class"),
                "role": d.get("role") or d.get("device_role"),
                "config_context": d.get("config_context", {}),
            }
            for d in results
        ],
        metrics={"device_count": len(results), "software_versions": versions},
        artifact=artifact,
        correlate_hints=[
            "Software version anomalies vs peers can indicate a recent/in-flight upgrade (cross-check remedy CRQs).",
        ],
    )
    report.emit()


if __name__ == "__main__":
    main()
