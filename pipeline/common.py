"""Shared client for netanalyst collectors.

Design goals:
- Zero third-party dependencies (stdlib only) so the demo runs anywhere.
- Heavy raw telemetry is written to artifacts/<source>.json, NEVER printed.
- Collectors print ONLY a compact SourceReport (fixed schema) to stdout. That
  compact object is what a subagent hands back to the netanalyst orchestrator,
  which is the core token-minimization mechanism of this pipeline.
"""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "config" / "sources.json"
FIXTURES_DIR = REPO_ROOT / "fixtures"
ARTIFACTS_DIR = REPO_ROOT / "artifacts"


def _load_env_file() -> None:
    """Load config/netanalyst.env if present (simple KEY=VALUE parser)."""
    env_path = REPO_ROOT / "config" / "netanalyst.env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


def is_mock() -> bool:
    _load_env_file()
    return os.environ.get("NETANALYST_MOCK", "1") == "1"


def _source_config(source: str) -> dict[str, Any]:
    cfg = json.loads(CONFIG_PATH.read_text())
    try:
        return cfg["sources"][source]
    except KeyError as exc:
        raise SystemExit(f"Unknown source '{source}' in {CONFIG_PATH}") from exc


def fetch(source: str, path: str, mock_fixture: str, params: dict | None = None) -> Any:
    """Return parsed JSON for an API path, or the bundled fixture in mock mode.

    In mock mode we read fixtures/<source>/<mock_fixture>. In live mode we issue
    an authenticated GET against <base_url><path>.
    """
    if is_mock():
        fixture_path = FIXTURES_DIR / source / mock_fixture
        if not fixture_path.exists():
            raise SystemExit(f"Missing mock fixture: {fixture_path}")
        return json.loads(fixture_path.read_text())

    conf = _source_config(source)
    token = os.environ.get(conf["token_env"], "")
    if not token:
        raise SystemExit(
            f"No token for {source} (set {conf['token_env']} or NETANALYST_MOCK=1)"
        )
    url = conf["base_url"].rstrip("/") + path
    if params:
        from urllib.parse import urlencode

        url += "?" + urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    })
    ctx = None if conf.get("verify_tls", True) else ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:  # pragma: no cover - network dependent
        raise SystemExit(f"{source} API request failed: {exc}")


def write_artifact(source: str, data: Any) -> str:
    """Dump full raw telemetry to artifacts/<source>.json and return its path.

    The orchestrator does NOT read this by default; it only sees the compact
    SourceReport. It can drill into the artifact on demand.
    """
    ARTIFACTS_DIR.mkdir(exist_ok=True)
    out = ARTIFACTS_DIR / f"{source}.json"
    out.write_text(json.dumps(data, indent=2))
    return str(out.relative_to(REPO_ROOT))


@dataclass
class SourceReport:
    """Compact, fixed-schema handoff object returned by every collector.

    Keep this SMALL. It is the only thing that crosses the subagent -> orchestrator
    boundary. Push detail into the artifact, keep signal here.
    """

    source: str
    status: str = "ok"  # ok | degraded | error | no_data
    window: str = ""
    summary: str = ""
    key_findings: list[str] = field(default_factory=list)
    entities: list[dict] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    artifact: str = ""
    correlate_hints: list[str] = field(default_factory=list)
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    def emit(self) -> None:
        """Print the compact report as JSON to stdout (the handoff payload)."""
        print(json.dumps(asdict(self), indent=2))


def base_arg_parser(description: str) -> argparse.ArgumentParser:
    """Common CLI args shared by all collectors."""
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--app", default="", help="Application ID (e.g. APP-4821)")
    p.add_argument("--devices", default="", help="Comma-separated device names to scope to")
    p.add_argument("--window", default="PT6H", help="Lookback window, ISO-8601 duration (e.g. PT6H)")
    p.add_argument("--datacenter", default="", help="Datacenter code to scope to")
    return p


def parse_devices(devices_arg: str) -> list[str]:
    return [d.strip() for d in devices_arg.split(",") if d.strip()]


def die(msg: str) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(1)
