---
name: collect-extrahop
description: Collect network drops and latency (TCP retransmits, RTT, packet drops, HTTP 5xx) from ExtraHop for an application's flows. Use when netanalyst needs wire-level evidence of transport degradation and its blast radius on the application experience.
disable-model-invocation: true
---

# collect-extrahop

extrahop measures **network drops and latency** at the wire. It shows how a network fault translated into application-visible impact (retransmits, RTT, drops, 5xx).

## Run

```bash
python3 -m pipeline.collectors.extrahop --app <APP_ID> --window PT6H
```

## Output (compact SourceReport → stdout)

Return ONLY the printed JSON. Full L4/L7 data goes to `artifacts/extrahop.json`.

Key signal: `metrics.peak_retransmit_pct`, `metrics.peak_rtt_ms`, `metrics.peak_5xx_pct`, and `metrics.peak_times`. Drops/retransmits appearing downstream of a flapping core interface indicate a transport-layer cause, not an application bug.

## Live API

Endpoint: `GET {base_url}/applications/{app}/l4?window={window}`. Set `EXTRAHOP_TOKEN` + `NETANALYST_MOCK=0` for live mode.
