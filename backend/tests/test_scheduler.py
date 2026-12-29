from datetime import datetime, timedelta

import pytest

from app.jobs.scheduler import run_bounded, should_run


def test_scheduler_respects_interval_and_bounded_retry():
    now = datetime(2027, 1, 10, 8)
    assert should_run(now, None, timedelta(minutes=15))
    assert not should_run(now, now - timedelta(minutes=1), timedelta(minutes=15))
    attempts = 0

    def operation():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise RuntimeError("temporary")
        return "SUCCESS"

    assert run_bounded(operation, max_attempts=3) == "SUCCESS"
    assert attempts == 3
    with pytest.raises(RuntimeError):
        run_bounded(lambda: (_ for _ in ()).throw(RuntimeError("permanent")), max_attempts=2)
