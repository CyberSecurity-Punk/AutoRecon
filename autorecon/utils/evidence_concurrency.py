"""Bound the pure record-processing stage of an offline evidence import."""

from collections import deque
from collections.abc import Callable, Generator, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from itertools import islice

from autorecon.core.exceptions import AutoReconError, ConfigurationError

DEFAULT_EVIDENCE_WORKERS = 1
MAX_EVIDENCE_WORKERS = 8
DEFAULT_EVIDENCE_QUEUE = 8
MAX_EVIDENCE_QUEUE = 64


def _evaluate[Record, Result](transform: Callable[[Record], Result], record: Record) -> Result:
    try:
        return transform(record)
    except Exception:
        raise AutoReconError("Offline evidence processing failed.") from None


def _queued_results[Record, Result](
    executor: ThreadPoolExecutor,
    transform: Callable[[Record], Result],
    records: Iterable[Record],
    queue_size: int,
) -> Generator[Result, None, None]:
    source = iter(records)
    pending = deque(
        executor.submit(_evaluate, transform, record) for record in islice(source, queue_size)
    )
    while pending:
        yield pending.popleft().result()
        try:
            record = next(source)
        except StopIteration:
            yield from (future.result() for future in pending)
            return
        pending.append(executor.submit(_evaluate, transform, record))


@contextmanager
def ordered_evidence_map[Record, Result](
    transform: Callable[[Record], Result],
    records: Iterable[Record],
    *,
    workers: int = DEFAULT_EVIDENCE_WORKERS,
    queue_size: int = DEFAULT_EVIDENCE_QUEUE,
) -> Iterator[Iterator[Result]]:
    """Yield results in input order, bounded by outstanding work and completed results."""
    if type(workers) is not int or not 1 <= workers <= MAX_EVIDENCE_WORKERS:
        raise ConfigurationError(f"Evidence workers must be between 1 and {MAX_EVIDENCE_WORKERS}.")
    if type(queue_size) is not int or not 1 <= queue_size <= MAX_EVIDENCE_QUEUE:
        raise ConfigurationError(f"Evidence queue size must be between 1 and {MAX_EVIDENCE_QUEUE}.")

    if workers == 1:
        with closing(_evaluate(transform, record) for record in records) as results:
            yield results
        return

    executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="autorecon-evidence")
    try:
        with closing(_queued_results(executor, transform, records, queue_size)) as results:
            yield results
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
