---
name: collect-nnmi
description: Collect network device faults and incidents (link down, flapping, node restart, protocol adjacency loss) from NNMi for scoped devices in a time window. Use when netanalyst needs to know what faulted and when, to establish the incident onset time.
disable-model-invocation: true
---

# collect-nnmi

nnmi reports **network device faults / incidents**. Its most important output for correlation is the **earliest fault timestamp per device**.

## Run

```bash
python3 -m pipeline.collectors.nnmi --devices <d1,d2,...> --window PT6H
```

## Output (compact SourceReport → stdout)

Return ONLY the printed JSON. Full incident list goes to `artifacts/nnmi.json`.

Key signal:
- `metrics.earliest_first_seen` — the incident onset; compare against remedy `actual_start`.
- `status` is `degraded` when any critical/major fault exists.
- Incidents are pre-sorted by severity.

## Live API

Endpoint: `GET {base_url}/incidents?window={window}`. Set `NNMI_TOKEN` + `NETANALYST_MOCK=0` for live mode.
