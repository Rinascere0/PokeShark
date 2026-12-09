"""What is kept of the games played: one line of JSON for each game that ended, in the data directory.

A line is the record of the table (the seed, the set-up and the answers that decided something: ``Table.replay``
plays it again) with when and where it was written.  A game that was left before it ended is not kept.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping

NAME = "records.jsonl"
OUTCOMES = ("win", "loss", "draw", "unfinished")


def record_file(data_dir) -> Path:
    return Path(data_dir) / NAME


def append(data_dir, record: Mapping[str, Any]) -> None:
    """Write one record at the end of the file; the directory is made when it is not there."""
    path = record_file(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")


def read(data_dir) -> list[dict]:
    """Every record that is whole (a line a crash cut short is left out)."""
    path = record_file(data_dir)
    if not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records


def summary(data_dir) -> dict:
    """How many games are kept, and how they came out for the player."""
    counts: dict[str, int] = {"games": 0, **dict.fromkeys(OUTCOMES, 0)}
    for record in read(data_dir):
        counts["games"] += 1
        outcome = (record.get("outcome") or {}).get("outcome")
        if outcome in counts:
            counts[outcome] += 1
    return counts
