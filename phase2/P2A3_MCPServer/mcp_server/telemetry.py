"""Observability: an append-only audit log and per-tool metrics.

The audit log answers "who did what". Metrics track invocation count, error rate,
and latency percentiles (p50 / p95 / p99) per tool. Kept simple -- a real server
would export these to Prometheus or similar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class AuditEntry:
    at: str
    client_id: str
    method: str
    target: str
    outcome: str

    def __str__(self) -> str:
        return f"{self.at}  {self.client_id:<10}  {self.method:<14}  {self.target:<22}  {self.outcome}"


class AuditLog:
    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []

    def record(self, client_id: str, method: str, target: str, outcome: str) -> None:
        self._entries.append(
            AuditEntry(datetime.now(timezone.utc).isoformat(), client_id, method, target, outcome)
        )

    @property
    def entries(self) -> list[AuditEntry]:
        return list(self._entries)


@dataclass
class _Stat:
    calls: int = 0
    errors: int = 0
    latencies_ms: list[float] = field(default_factory=list)


class Metrics:
    def __init__(self) -> None:
        self._by_tool: dict[str, _Stat] = {}

    def record(self, tool: str, latency_ms: float, error: bool) -> None:
        stat = self._by_tool.setdefault(tool, _Stat())
        stat.calls += 1
        if error:
            stat.errors += 1
        stat.latencies_ms.append(latency_ms)

    def report(self) -> list[dict]:
        out = []
        for tool, stat in self._by_tool.items():
            ordered = sorted(stat.latencies_ms)
            out.append(
                {
                    "tool": tool,
                    "calls": stat.calls,
                    "errorRate": 0.0 if stat.calls == 0 else stat.errors / stat.calls,
                    "p50ms": _percentile(ordered, 50),
                    "p95ms": _percentile(ordered, 95),
                    "p99ms": _percentile(ordered, 99),
                }
            )
        return out


def _percentile(ordered: list[float], pct: int) -> float:
    if not ordered:
        return 0.0
    idx = math.ceil(pct / 100 * len(ordered)) - 1
    idx = max(0, min(idx, len(ordered) - 1))
    return round(ordered[idx], 2)
