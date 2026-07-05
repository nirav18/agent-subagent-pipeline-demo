---
name: collect-nautobot
description: Look up SSoT device inventory details (model, OS/software version, mgmt IP, serial, status) from Nautobot for a set of scoped devices. Use when netanalyst needs authoritative device facts, or to spot software-version anomalies that hint at recent upgrades.
disable-model-invocation: true
---

# collect-nautobot

nautobot is the **Source of Truth (SSoT) for network devices**. Use it to enrich each scoped device with its authoritative facts.

## Run

```bash
python3 -m pipeline.collectors.nautobot --devices <d1,d2,...> --datacenter <DC>
```

`--devices` accepts device **names or IP addresses** (comma-separated); each entry is matched against the device `name` or its `primary_ip`. Use this directly when no APM ID is available and the prompt only gives a device or IP.

## Attributes collected (per device in scope)

Each device entity in the report carries:

| Attribute | Field |
|-----------|-------|
| device name | `name` |
| ip address | `ip_address` |
| serial | `serial` |
| environment | `environment` |
| zone | `zone` |
| location | `location` |
| network group | `network_group` |
| code | `code` |
| fabric | `fabric` |
| class | `class` |
| role | `role` |
| config context | `config_context` |

## Output (compact SourceReport → stdout)

Return ONLY the printed JSON. Full inventory goes to `artifacts/nautobot.json`.

Useful signal: `key_findings` lists `name: role / env / zone / ip / serial`. A device whose software version differs from its peers often indicates an in-flight or recent upgrade — flag it for remedy correlation.

## Live API

Endpoint: `GET {base_url}/dcim/devices/?site={datacenter}`. Set `NAUTOBOT_TOKEN` + `NETANALYST_MOCK=0` for live mode.
