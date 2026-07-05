---
name: collect-remedy
description: Query Remedy change management for historical CRQs in a window that touch scoped devices/datacenter and could explain an outage or incident. Use when netanalyst needs to determine whether a change caused the observed faults (change-vs-fault correlation).
disable-model-invocation: true
---

# collect-remedy

remedy is **change management**. Use it to find historical CRQs impacting an outage or incident — specifically implemented changes on the scoped CIs within the window.

## Run

```bash
python3 -m pipeline.collectors.remedy --devices <d1,d2,...> --datacenter <DC> --window PT24H
```

Use a wider window than the telemetry collectors (e.g. `PT24H`) so a change made shortly before the incident is captured.

## Output (compact SourceReport → stdout)

Return ONLY the printed JSON. Full change list goes to `artifacts/remedy.json`.

Key signal: `key_findings` lists in-scope CRQs with `status`, `affected_ci`, and `start`. A change whose `actual_start` immediately precedes the nnmi earliest `first_seen` on the **same CI** is the likely root cause. `entities[].start` supports timeline alignment.

## Live API

Endpoint: `GET {base_url}/changes?window={window}&datacenter={datacenter}`. Set `REMEDY_TOKEN` + `NETANALYST_MOCK=0` for live mode.
