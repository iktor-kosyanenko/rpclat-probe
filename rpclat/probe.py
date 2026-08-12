"""Probe JSON-RPC endpoints for latency and block freshness."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable

BLOCK_NUMBER_METHOD = "eth_blockNumber"
Transport = Callable[[str, str, float], object]


class ProbeError(RuntimeError):
    """Raised when an endpoint fails or returns an unusable payload."""


@dataclass(frozen=True)
class Endpoint:
    label: str
    url: str


@dataclass
class Sample:
    label: str
    url: str
    latency_ms: float
    block_number: int | None
    ok: bool
    error: str | None = None


def parse_endpoints(text: str) -> list[Endpoint]:
    """Turn file contents into endpoints, skipping blanks and `#` comments."""
    endpoints: list[Endpoint] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) == 1:
            endpoints.append(Endpoint(label=parts[0], url=parts[0]))
        else:
            endpoints.append(Endpoint(label=parts[0], url=parts[1].strip()))
    return endpoints


def http_transport(url: str, method: str, timeout: float) -> object:
    """Send one JSON-RPC request and return its `result` field."""
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": []})
    request = urllib.request.Request(
        url,
        data=payload.encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ProbeError(f"request failed: {exc}") from exc
    if not isinstance(body, dict):
        raise ProbeError("response was not a JSON object")
    if body.get("error"):
        raise ProbeError(str(body["error"]))
    return body.get("result")


def decode_block_number(result: object) -> int | None:
    """Convert a hex quantity from the node into an integer block height."""
    if not isinstance(result, str) or not result.startswith("0x"):
        return None
    try:
        return int(result, 16)
    except ValueError:
        return None


def probe_endpoint(endpoint: Endpoint, transport: Transport, timeout: float) -> Sample:
    """Run one probe round and time the round trip."""
    started = time.perf_counter()
    try:
        result = transport(endpoint.url, BLOCK_NUMBER_METHOD, timeout)
    except ProbeError as exc:
        elapsed = (time.perf_counter() - started) * 1000
        return Sample(endpoint.label, endpoint.url, round(elapsed, 2), None, False, str(exc))
    elapsed = (time.perf_counter() - started) * 1000
    block = decode_block_number(result)
    return Sample(endpoint.label, endpoint.url, round(elapsed, 2), block, True, None)


def probe_all(
    endpoints: list[Endpoint],
    samples: int,
    transport: Transport = http_transport,
    timeout: float = 5.0,
) -> list[Sample]:
    """Collect `samples` rounds per endpoint, keeping failures as samples."""
    collected: list[Sample] = []
    for _ in range(max(1, samples)):
        for endpoint in endpoints:
            collected.append(probe_endpoint(endpoint, transport, timeout))
    return collected
