from collections.abc import Callable
from datetime import datetime, timedelta
from time import sleep
from typing import TypeVar

T = TypeVar("T")


def should_run(now: datetime, last_run: datetime | None, interval: timedelta) -> bool:
    if interval <= timedelta(0):
        raise ValueError("interval must be positive")
    return last_run is None or now - last_run >= interval


def run_bounded(
    operation: Callable[[], T], *, max_attempts: int = 3, delay_seconds: float = 0
) -> T:
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")
    for attempt in range(max_attempts):
        try:
            return operation()
        except Exception:
            if attempt + 1 == max_attempts:
                raise
            if delay_seconds > 0:
                sleep(delay_seconds)
    raise RuntimeError("unreachable")
