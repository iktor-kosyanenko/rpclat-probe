"""SQLite storage for probe samples and per-endpoint summaries."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from .probe import Sample

SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    url TEXT NOT NULL,
    latency_ms REAL NOT NULL,
    block_number INTEGER,
    ok INTEGER NOT NULL,
    error TEXT,
    captured_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

SUMMARY_SQL = """
SELECT label,
       COUNT(*) AS rounds,
       SUM(ok) AS successes,
       AVG(CASE WHEN ok = 1 THEN latency_ms END) AS avg_latency_ms,
       MAX(block_number) AS best_block,
       (SELECT error FROM samples inner_sample
         WHERE inner_sample.label = samples.label AND inner_sample.ok = 0
         ORDER BY inner_sample.id DESC LIMIT 1) AS last_error
FROM samples
GROUP BY label
ORDER BY label
"""


@dataclass(frozen=True)
class Summary:
    label: str
    rounds: int
    successes: int
    avg_latency_ms: float | None
    best_block: int | None
    last_error: str | None

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "rounds": self.rounds,
            "successes": self.successes,
            "avg_latency_ms": None
            if self.avg_latency_ms is None
            else round(self.avg_latency_ms, 2),
            "best_block": self.best_block,
            "last_error": self.last_error,
        }


def connect(path: str | Path) -> sqlite3.Connection:
    """Open the database and make sure the schema exists."""
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    return connection


def save_samples(connection: sqlite3.Connection, samples: list[Sample]) -> int:
    """Insert every sample, failures included, and return the row count."""
    rows = [
        (sample.label, sample.url, sample.latency_ms, sample.block_number, int(sample.ok), sample.error)
        for sample in samples
    ]
    with connection:
        connection.executemany(
            "INSERT INTO samples (label, url, latency_ms, block_number, ok, error)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
    return len(rows)


def summarize(connection: sqlite3.Connection) -> list[Summary]:
    """Group stored samples by endpoint label."""
    return [Summary(**dict(row)) for row in connection.execute(SUMMARY_SQL)]
