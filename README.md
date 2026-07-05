# netanalyst — Agent / Subagent Telemetry Pipeline

`netanalyst` is a master **orchestrator agent** for network telemetry. It investigates
network/application incidents by delegating data collection to specialist **subagents**
(one per system), correlating their findings, and producing a root-cause insight report.

The design is built for **token efficiency**: subagents fetch large raw telemetry, dump it
to disk, and hand back only a compact fixed-schema summary. The orchestrator reasons over
those small summaries, not the raw payloads.

## Architecture

```
                        ┌─────────────────────────────┐
   /netanalyst  ───────▶│   netanalyst (orchestrator) │
                        └──────────────┬──────────────┘
        delegates (Task) to specialist subagents, passing only minimal scope
   ┌───────────┬───────────┬───────────┬───────────┬───────────┐
   ▼           ▼           ▼           ▼           ▼           ▼
 netauto    nautobot     nnmi      infovista    extrahop     remedy
 app→scope  SSoT inv.   faults    perf metrics  drops/lat.   change CRQs
   │           │           │           │           │           │
   └── each runs a collector script (via its collect-* skill) ──┘
                    │ raw telemetry → artifacts/<source>.json
                    │ compact SourceReport (JSON) → back to netanalyst
                    ▼
        python3 -m pipeline.synthesize  → timeline + root-cause hypothesis
                    ▼
              Insight Report
```

`netanalyst` is the **only** user-invocable agent. The six collectors below are
**internal subagents** — launched by netanalyst via the Task tool (subagent-to-subagent),
not invoked directly by the user. Each is structured as **Task / Action / Output**.

| System | Role | Subagent (internal) | Skill |
|--------|------|----------|-------|
| **netauto** | Application ID → datacenter + firewall + device scope | `.cursor/agents/netauto.md` | `collect-netauto` |
| **nautobot** | SSoT for network devices (inventory) | `.cursor/agents/nautobot.md` | `collect-nautobot` |
| **nnmi** | Network device faults / incidents | `.cursor/agents/nnmi.md` | `collect-nnmi` |
| **infovista** | Performance metrics | `.cursor/agents/infovista.md` | `collect-infovista` |
| **extrahop** | Network drops and latency | `.cursor/agents/extrahop.md` | `collect-extrahop` |
| **remedy** | Change management (historical CRQs impacting outages) | `.cursor/agents/remedy.md` | `collect-remedy` |

## Token-minimizing context handoff

This is the key mechanism:

1. **Scope down, not up.** The orchestrator passes each subagent only what it needs
   (app id, device list, datacenter, window) — never the whole conversation.
2. **Raw stays out of context.** Collector scripts write full payloads to
   `artifacts/<source>.json`. That file is *not* returned to the orchestrator.
3. **Compact `SourceReport` only.** Each subagent returns a ~20-line JSON with `status`,
   `summary`, `key_findings`, `entities`, `metrics`, `artifact` (a pointer), and
   `correlate_hints`. Context isolation means the noisy intermediate work never touches
   the main conversation.
4. **Deterministic correlation.** `pipeline/synthesize.py` merges the artifacts into a
   single timeline + root-cause hypothesis, so the orchestrator narrates a cheap,
   reproducible result instead of re-ingesting every payload.

## How to run it

### As a Cursor agent (the intended usage)

In Cursor, invoke the orchestrator:

```
/netanalyst investigate degraded performance for APP-4821 over the last 6 hours
```

`netanalyst` will fan out to the subagents, correlate, and return the insight report.

### As a plain pipeline (to see the mechanics / verify)

Runs against bundled mock fixtures by default (`NETANALYST_MOCK=1`):

```bash
python3 -m pipeline.collectors.netauto   --app APP-4821
python3 -m pipeline.collectors.nautobot  --devices cor-east-2b,dst-east-2a,lb-east-2a --datacenter DC-EAST-2
python3 -m pipeline.collectors.nnmi      --devices cor-east-2b,dst-east-2a,lb-east-2a --window PT6H
python3 -m pipeline.collectors.infovista --devices cor-east-2b,dst-east-2a,lb-east-2a --window PT6H
python3 -m pipeline.collectors.extrahop  --app APP-4821 --window PT6H
python3 -m pipeline.collectors.remedy    --devices cor-east-2b,dst-east-2a,lb-east-2a --datacenter DC-EAST-2 --window PT24H
python3 -m pipeline.synthesize
```

Each collector prints its compact `SourceReport`; `synthesize` prints the correlated
timeline and root-cause hypothesis.

## Going live (real APIs)

1. `cp config/netanalyst.example.env config/netanalyst.env`
2. Set `NETANALYST_MOCK=0` and fill in the `*_TOKEN` values.
3. Adjust endpoints in `config/sources.json`.

Tokens are read from env only and are gitignored. No third-party Python packages are
required (stdlib only).

## Layout

```
.cursor/
  agents/     netanalyst.md + 6 collector subagents
  skills/     collect-* skills (one per system, API + usage)
pipeline/
  common.py           shared client: config, HTTP+auth, mock, artifacts, SourceReport
  collectors/*.py     one collector per system
  synthesize.py       timeline + root-cause correlation
config/       sources.json (endpoints) + netanalyst.example.env (secrets template)
fixtures/     bundled mock API responses (a coherent incident scenario)
artifacts/    runtime raw telemetry dumps (gitignored)
```

## Demo scenario

The fixtures encode one story: firmware change **CRQ-10574** on core switch `cor-east-2b`
(08:12Z) triggers a control-plane reload and interface flapping (nnmi 08:15–08:16Z),
CPU/discard spikes (infovista), and TCP retransmits / RTT / 5xx for **APP-4821**
(extrahop). `synthesize` correlates the change to the first fault on the same CI and
flags CRQ-10574 as the high-confidence root cause, recommending the documented backout.
