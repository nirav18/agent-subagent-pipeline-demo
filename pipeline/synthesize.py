"""Deterministic correlation helper for netanalyst.

Reads the raw artifacts produced by the collectors, builds a single ordered
timeline, and proposes a root-cause hypothesis by matching implemented changes
(remedy) against the earliest faults (nnmi) on the same CI. This gives the
orchestrator a cheap, reproducible correlation it can narrate — without having
to re-ingest every raw payload into context.

Usage:
  python -m pipeline.synthesize
"""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.common import ARTIFACTS_DIR


def _load(name: str) -> dict:
    p = ARTIFACTS_DIR / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def build_timeline() -> list[dict]:
    events: list[dict] = []
    for c in _load("remedy").get("changes", []):
        ts = c.get("actual_start") or c.get("scheduled_start")
        if ts:
            events.append({"time": ts, "source": "remedy", "ci": ",".join(c.get("affected_ci", [])),
                           "event": f"CHANGE {c['crq']} [{c['status']}] {c['summary']}"})
    for i in _load("nnmi").get("incidents", []):
        events.append({"time": i.get("first_seen", ""), "source": "nnmi", "ci": i.get("node", ""),
                       "event": f"FAULT [{i['severity']}] {i.get('interface','')} {i['message']}"})
    for s in _load("infovista").get("series", []):
        if s.get("peak_time"):
            events.append({"time": s["peak_time"], "source": "infovista", "ci": s.get("device", ""),
                           "event": f"PERF {s['metric']} peak {s.get('peak')}{s.get('unit','')}"})
    for f in _load("extrahop").get("flows", []):
        if f.get("peak_time"):
            events.append({"time": f["peak_time"], "source": "extrahop", "ci": f.get("name", ""),
                           "event": f"TRAFFIC {f['name']} retrans {f['tcp_retransmit_rate_pct_peak']}% rtt {f['rtt_ms_peak']}ms"})
    return sorted(events, key=lambda e: e["time"])


def root_cause() -> dict:
    incidents = _load("nnmi").get("incidents", [])
    changes = [c for c in _load("remedy").get("changes", []) if c.get("status") == "Implemented"]
    if not incidents or not changes:
        return {"confidence": "low", "hypothesis": "Insufficient data to correlate a change to faults."}

    earliest_by_ci: dict[str, str] = {}
    for i in incidents:
        node = i.get("node", "")
        ts = i.get("first_seen", "")
        if node and (node not in earliest_by_ci or ts < earliest_by_ci[node]):
            earliest_by_ci[node] = ts

    for c in changes:
        start = c.get("actual_start") or c.get("scheduled_start", "")
        for ci in c.get("affected_ci", []):
            fault_ts = earliest_by_ci.get(ci)
            if fault_ts and start and start <= fault_ts:
                return {
                    "confidence": "high",
                    "crq": c["crq"],
                    "ci": ci,
                    "change_start": start,
                    "first_fault": fault_ts,
                    "hypothesis": (
                        f"{c['crq']} ({c['summary']}) started at {start} on {ci}; the first fault on {ci} "
                        f"appeared at {fault_ts}, immediately after. The change is the likely root cause."
                    ),
                    "recommended_action": c.get("backout_plan") or "Review change and consider backout.",
                }
    return {"confidence": "medium",
            "hypothesis": "Implemented changes exist in scope but none directly precede a fault on the same CI."}


def main() -> None:
    result = {"timeline": build_timeline(), "root_cause": root_cause()}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
