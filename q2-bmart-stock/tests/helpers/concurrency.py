"""병렬 요청 실행기.

- run_simultaneously: threading.Barrier 로 모든 스레드가 준비될 때까지 기다렸다가 '동시에' 출발시킨다.
  스레드 생성 시점 차이 때문에 요청이 사실상 순차 실행되는 것을 막아 레이스를 최대한 유발한다.
- run_staggered: 지정한 간격(ms)으로 요청을 하나씩 출발시킨다. "수십 ms 간격 도달" 시나리오 재현용.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, TypeVar

T = TypeVar("T")


def run_simultaneously(tasks: list[Callable[[], T]], timeout: float = 10) -> list[T]:
    barrier = threading.Barrier(len(tasks))

    def wrap(task: Callable[[], T]) -> T:
        barrier.wait(timeout=timeout)
        return task()

    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        futures = [pool.submit(wrap, t) for t in tasks]
        return [f.result(timeout=timeout) for f in futures]


def run_staggered(tasks: list[Callable[[], T]], interval_ms: int, timeout: float = 10) -> list[T]:
    """tasks[i] 는 i * interval_ms 뒤에 출발한다. 결과는 출발 순서대로 반환."""
    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        futures = []
        for i, task in enumerate(tasks):
            if i:
                time.sleep(interval_ms / 1000)
            futures.append(pool.submit(task))
        return [f.result(timeout=timeout) for f in futures]
