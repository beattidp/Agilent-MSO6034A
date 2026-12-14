"""Bench profile loader mapping project signal names to MSO6034A pod bits."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class ScopeProfile:
    """Project-specific probe and connection profile."""

    name: str
    host: str
    port: int
    pod: int
    threshold_v: float
    signals: dict[str, int]


def load_profile(path: str | Path) -> ScopeProfile:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return ScopeProfile(
        name=data["name"],
        host=data["host"],
        port=int(data.get("port", 5025)),
        pod=int(data.get("pod", 1)),
        threshold_v=float(data.get("threshold_v", 1.65)),
        signals={k: int(v) for k, v in data["signals"].items()},
    )
