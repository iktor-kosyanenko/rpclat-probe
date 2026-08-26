"""Command line entry point for the JSON-RPC latency probe."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .probe import parse_endpoints, probe_all
from .store import Summary, connect, save_samples, summarize


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rpclat",
        description="Measure JSON-RPC latency and block freshness.",
    )
    parser.add_argument("endpoints", type=Path, help="file with one endpoint per line")
    parser.add_argument("--samples", type=int, default=5, help="rounds per endpoint (default 5)")
    parser.add_argument("--timeout", type=float, default=5.0, help="socket timeout in seconds")
    parser.add_argument("--db", type=Path, default=Path("rpclat.sqlite3"), help="sqlite file")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    return parser


def render_text(summaries: list[Summary]) -> str:
    header = f"{'endpoint':<16}{'rounds':>7}{'ok':>4}{'avg_ms':>9}{'best_block':>12}  last_error"
    lines = [header, "-" * len(header)]
    for item in summaries:
        average = "-" if item.avg_latency_ms is None else f"{item.avg_latency_ms:.2f}"
        block = "-" if item.best_block is None else str(item.best_block)
        lines.append(
            f"{item.label:<16}{item.rounds:>7}{item.successes:>4}"
            f"{average:>9}{block:>12}  {item.last_error or '-'}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.samples < 1:
        print("samples must be at least 1", file=sys.stderr)
        return 2
    try:
        text = args.endpoints.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"cannot read endpoints file: {exc}", file=sys.stderr)
        return 2
    endpoints = parse_endpoints(text)
    if not endpoints:
        print("no endpoints found in file", file=sys.stderr)
        return 2
    samples = probe_all(endpoints, args.samples, timeout=args.timeout)
    connection = connect(args.db)
    with connection:
        save_samples(connection, samples)
        summaries = summarize(connection)
    connection.close()
    if args.json:
        print(json.dumps([item.as_dict() for item in summaries], indent=2))
    else:
        print(render_text(summaries))
    return 0 if any(item.successes for item in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
