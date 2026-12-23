"""Differences between Python on a device and Python inside a browser."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable

IN_BROWSER = sys.platform == "emscripten"


async def offload[T](work: Callable[[], T]) -> T:
    """Run heavy work without freezing the app. Browsers have no threads for it."""
    if IN_BROWSER:
        await asyncio.sleep(0)
        return work()
    return await asyncio.to_thread(work)
