"""CPU 密集工作的排程。

程式生成、ZIP 壓縮與 SQLite 讀取受限於 GIL，讓大量執行緒同時執行會互相搶鎖
（實測 20 執行緒時吞吐量只剩單執行緒的 1/8）。這裡讓請求在 event loop 上排隊，
同時只放少量工作進執行緒；排隊中的請求不佔用執行緒。要利用多核心請增加 uvicorn workers。
"""
from typing import Callable, TypeVar

import anyio
from anyio.lowlevel import RunVar

import config

T = TypeVar("T")

_cpu_limiter: RunVar = RunVar("wsgen_cpu_limiter")


def _limiter() -> anyio.CapacityLimiter:
    try:
        return _cpu_limiter.get()
    except LookupError:
        limiter = anyio.CapacityLimiter(config.CPU_CONCURRENCY)
        _cpu_limiter.set(limiter)
        return limiter


async def run_cpu(fn: Callable[[], T]) -> T:
    return await anyio.to_thread.run_sync(fn, limiter=_limiter())
