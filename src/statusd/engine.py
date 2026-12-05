"""Glue: two snapshots in, a complete :class:`~statusd.models.Diff` out."""

from __future__ import annotations

from pathlib import Path

from statusd.config import Config
from statusd.diff import compute_diff
from statusd.models import Diff, Snapshot
from statusd.rag import score_workstreams
from statusd.registers import build_registers
from statusd.sources import load_snapshot


def analyze(last: Snapshot, this: Snapshot, cfg: Config) -> Diff:
    diff = compute_diff(last, this, cfg)
    score_workstreams(diff, cfg)
    diff.registers = build_registers(diff)
    if last.as_of and this.as_of and last.as_of >= this.as_of:
        diff.notes.append(f"The 'last' snapshot ({last.as_of}) is not older than 'this' "
                          f"snapshot ({this.as_of}); check the argument order.")
    return diff


def run(last: list[str | Path], this: list[str | Path], cfg: Config,
        last_as_of: str = "", this_as_of: str = "") -> Diff:
    return analyze(load_snapshot(last, cfg, last_as_of), load_snapshot(this, cfg, this_as_of), cfg)
