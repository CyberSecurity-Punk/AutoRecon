from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event, Lock
from unittest.mock import Mock

import pytest

from autorecon.core.exceptions import AutoReconError, ConfigurationError
from autorecon.utils import evidence_concurrency
from autorecon.utils.evidence_concurrency import ordered_evidence_map


def test_workers_process_concurrently_with_backpressure_and_order() -> None:
    first_started = Event()
    third_started = Event()
    release = Event()
    lock = Lock()
    consumed: list[int] = []
    completed: list[int] = []
    active = peak = 0

    def records() -> Iterator[int]:
        for record in range(6):
            consumed.append(record)
            yield record

    def process(record: int) -> int:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        if record == 0:
            first_started.set()
            assert release.wait(5)
        if record == 2:
            third_started.set()
            assert release.wait(5)
        with lock:
            completed.append(record)
            active -= 1
        return record * 2

    def collect() -> list[int]:
        with ordered_evidence_map(process, records(), workers=2, queue_size=3) as results:
            assert consumed == []
            return list(results)

    with ThreadPoolExecutor(max_workers=1) as control:
        batch = control.submit(collect)
        try:
            assert first_started.wait(5)
            assert third_started.wait(5)
            assert consumed == [0, 1, 2]
            assert completed == [1]
        finally:
            release.set()
        assert batch.result(timeout=5) == [0, 2, 4, 6, 8, 10]

    assert peak == 2
    assert active == 0


def test_queue_capacity_can_be_smaller_than_worker_limit() -> None:
    source = Mock(side_effect=[1, 2, StopIteration])
    with ordered_evidence_map(str, iter(source, None), workers=4, queue_size=1) as results:
        source.assert_not_called()
        assert next(results) == "1"
        assert source.call_count == 1
        assert next(results) == "2"
        assert source.call_count == 2
        assert list(results) == []


def test_serial_default_does_not_start_a_thread_pool(monkeypatch: pytest.MonkeyPatch) -> None:
    executor = Mock(side_effect=AssertionError("serial import started a thread pool"))
    monkeypatch.setattr(evidence_concurrency, "ThreadPoolExecutor", executor)
    with ordered_evidence_map(str, range(3)) as results:
        assert list(results) == ["0", "1", "2"]
    executor.assert_not_called()


@pytest.mark.parametrize("workers", [1, 2])
def test_worker_failure_is_redacted_but_input_error_is_preserved(workers: int) -> None:
    def rejected(record: str) -> str:
        raise ValueError(record)

    def oversized() -> Iterator[str]:
        yield "valid"
        raise ConfigurationError("Evidence input exceeds the byte limit.")

    with (
        pytest.raises(AutoReconError, match=r"^Offline evidence processing failed\.$"),
        ordered_evidence_map(rejected, ["sensitive-value"], workers=workers) as results,
    ):
        list(results)

    with (
        pytest.raises(ConfigurationError, match="exceeds the byte limit"),
        ordered_evidence_map(str, oversized(), workers=workers) as results,
    ):
        list(results)


@pytest.mark.parametrize(("workers", "queue_size"), [(0, 8), (9, 8), (1, 0), (1, 65), (True, 8)])
def test_runtime_limits_reject_invalid_values(workers: int, queue_size: int) -> None:
    with (
        pytest.raises(ConfigurationError),
        ordered_evidence_map(str, [], workers=workers, queue_size=queue_size),
    ):
        pytest.fail("invalid runtime limit was accepted")


def test_early_exit_cancels_pending_tasks_and_waits_for_running_work(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = Event()
    running = Event()
    last_cancelled = Event()
    submitted: list[Future[int]] = []

    class ObservedExecutor(ThreadPoolExecutor):
        def submit(self, fn, /, *args, **kwargs):
            future = super().submit(fn, *args, **kwargs)
            submitted.append(future)
            if len(submitted) == 5:
                future.add_done_callback(
                    lambda done: last_cancelled.set() if done.cancelled() else None
                )
            return future

    monkeypatch.setattr(evidence_concurrency, "ThreadPoolExecutor", ObservedExecutor)

    def process(record: int) -> int:
        if record == 0:
            assert running.wait(5)
        else:
            running.set()
            assert release.wait(5)
        return record

    def consume_one() -> None:
        with ordered_evidence_map(process, range(10), workers=2, queue_size=5) as results:
            assert next(results) == 0
        assert list(results) == []

    with ThreadPoolExecutor(max_workers=1) as control:
        batch = control.submit(consume_one)
        try:
            assert last_cancelled.wait(5)
            assert submitted[-1].cancelled()
            assert not batch.done()
        finally:
            release.set()
        batch.result(timeout=5)
    assert len(submitted) == 5
