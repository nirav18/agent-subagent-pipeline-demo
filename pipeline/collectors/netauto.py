"""netauto collector: resolve an application ID to its datacenter, firewalls,
and network device scope. Runs FIRST in the pipeline because its output scopes
every other collector.

Usage:
  python -m pipeline.collectors.netauto --app APP-4821
"""

from __future__ import annotations

from pipeline.common import SourceReport, base_arg_parser, die, fetch, write_artifact


def main() -> None:
    args = base_arg_parser("Resolve app -> datacenter/firewall/device scope").parse_args()
    if not args.app:
        die("netauto requires --app <APPLICATION_ID>")

    data = fetch("netauto", f"/apps/{args.app}/topology", "app_map.json", {"app": args.app})
    artifact = write_artifact("netauto", data)

    devices = [d["name"] for d in data.get("devices", [])]
    firewalls = [f["name"] for f in data.get("firewalls", [])]
    dc = data.get("datacenter", "")

    report = SourceReport(
        source="netauto",
        status="ok",
        summary=(
            f"{data.get('name', args.app)} ({args.app}, {data.get('criticality', 'n/a')}) "
            f"maps to {dc}: {len(devices)} devices, {len(firewalls)} firewalls."
        ),
        key_findings=[
            f"Datacenter: {dc}",
            f"Firewalls: {', '.join(firewalls) or 'none'}",
            f"Network devices: {', '.join(devices) or 'none'}",
            f"Traffic path: {' -> '.join(data.get('traffic_path', []))}",
        ],
        entities=(
            [{"id": f, "type": "firewall", "datacenter": dc} for f in firewalls]
            + [{"id": d["name"], "type": d.get("role", "device"), "datacenter": dc}
               for d in data.get("devices", [])]
        ),
        metrics={"datacenter": dc, "device_scope": devices, "firewall_scope": firewalls},
        artifact=artifact,
        correlate_hints=[
            "Pass metrics.device_scope + metrics.datacenter to nautobot/nnmi/infovista/extrahop/remedy.",
        ],
    )
    report.emit()


if __name__ == "__main__":
    main()
