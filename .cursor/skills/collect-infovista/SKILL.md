---
name: collect-infovista
description: Collect performance metrics (CPU, interface utilization, discards, connection counts) from InfoVista for scoped devices and summarize baseline-vs-peak anomalies with timestamps. Use when netanalyst needs to quantify performance degradation and pinpoint peak times.
disable-model-invocation: true
---

# collect-infovista

infovista provides **performance metrics**. The collector reduces raw time series to **baseline-vs-peak anomalies (>=50% deviation)** with peak timestamps.

## Run

```bash
python3 -m pipeline.collectors.infovista --devices <d1,d2,...> --window PT6H
```

## Output (compact SourceReport → stdout)

Return ONLY the printed JSON. Full series go to `artifacts/infovista.json`.

Key signal: each `key_findings` entry is `device metric: baseline->peak (deviation%) @ peak_time`. Peak times cluster incident onset — align them with nnmi `first_seen` and extrahop peaks to confirm a single event.

## Live API

Endpoint: `GET {base_url}/metrics/summary?window={window}`. Set `INFOVISTA_TOKEN` + `NETANALYST_MOCK=0` for live mode.
