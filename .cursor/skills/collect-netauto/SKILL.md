---
name: collect-netauto
description: Resolve an application ID to its datacenter, firewalls, and network device scope via the netauto API. Use when starting a netanalyst investigation or when you have an app ID (e.g. APP-4821) and need the device/firewall scope before collecting telemetry.
disable-model-invocation: true
---

# collect-netauto

netauto maps an **application ID → datacenter + firewall devices + network device scope**. This runs FIRST because its output scopes every other collector.

## Run

```bash
python3 -m pipeline.collectors.netauto --app <APP_ID>
```

## Output (compact SourceReport → stdout)

Return ONLY the printed JSON to the orchestrator. Full topology is written to `artifacts/netauto.json` (do not paste it back).

Key fields the orchestrator needs:
- `metrics.datacenter` — pass as `--datacenter` to remedy/nautobot
- `metrics.device_scope` — pass as `--devices` (comma-joined) to nautobot/nnmi/infovista
- `metrics.firewall_scope` — firewall devices in the path

## Live API

Endpoint: `GET {base_url}/apps/{app}/topology` (see `config/sources.json`). Set `NETAUTO_TOKEN` and `NETANALYST_MOCK=0` for live mode; otherwise bundled fixtures are used.
