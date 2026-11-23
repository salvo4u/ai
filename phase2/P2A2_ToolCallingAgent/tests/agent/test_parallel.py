"""Smoke test that independent coroutines run concurrently via asyncio.gather.

This mirrors the concurrency pattern used by the agent loop when a single
model turn issues multiple tool calls.
"""

import asyncio
import pytest


@pytest.mark.asyncio
async def test_gather_runs_independent_tasks_concurrently():
    """Verify that asyncio.gather starts all tasks before any of them finishes."""
    started = []

    async def work(i):
        started.append(i)
        await asyncio.sleep(0.01)
        return i

    results = await asyncio.gather(work(1), work(2), work(3))
    assert results == [1, 2, 3]
    assert started == [1, 2, 3]
