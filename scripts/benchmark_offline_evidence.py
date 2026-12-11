"""Compare sequential and concurrent directory evidence imports on local files."""

import json
import sqlite3
import tracemalloc
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from shutil import copyfile
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from uuid import UUID, uuid4

from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.models.directory_observations import DirectoryImportSummary
from autorecon.storage.scope_review import ScopeReview
from autorecon.utils.evidence_file import open_evidence_lines

RECORDS = 1_000
REPEATS = 5
QUEUE_SIZE = 8
WORKER_COUNTS = (1, 4)
NOW = datetime(2026, 1, 2, 12, tzinfo=UTC)
HOST = "bench.example.test"
ORIGIN = f"https://{HOST}"


def prepare_input(folder: Path) -> UUID:
    baseline = ScopeReview(folder / "baseline.sqlite3", clock=lambda: NOW - timedelta(hours=1))
    operator = uuid4()
    scope = baseline.approve(
        operator,
        ScopeRules(domains=(DomainRule(name=HOST),), web_origins=(ORIGIN,)),
        acknowledged=True,
        expires_at=NOW + timedelta(hours=1),
    )
    assessment = baseline.open_assessment(
        scope.scope_id, operator, revision=scope.revision, acknowledged=True
    )
    with (folder / "evidence.jsonl").open("w", encoding="utf-8", newline="\n") as evidence:
        for index in range(RECORDS):
            record = {
                "schema_version": 1,
                "assessment_id": str(assessment),
                "scope_revision": scope.revision,
                "target_url": ORIGIN,
                "path": f"/docs/entry-{index:04d}%20reference/",
                "reported_status_code": (200, 301, 403, 404, 503)[index % 5],
                "reported_content_length": 512 + index,
                "content_type": "text/html",
                "observed_at": NOW.isoformat(),
                "source": "synthetic-benchmark",
            }
            evidence.write(json.dumps(record, separators=(",", ":")) + "\n")
    return assessment


def run_import(
    folder: Path, assessment: UUID, workers: int, *, measure_memory: bool = False
) -> tuple[DirectoryImportSummary, float, int]:
    database = folder / "trial.sqlite3"
    copyfile(folder / "baseline.sqlite3", database)
    review = ScopeReview(database, clock=lambda: NOW, initialize=False)
    if measure_memory:
        tracemalloc.start()
    start = perf_counter()
    try:
        with open_evidence_lines(folder / "evidence.jsonl", max_records=RECORDS) as records:
            summary = review.import_directory_observations(
                assessment, records, workers=workers, queue_size=QUEUE_SIZE
            )
        elapsed = perf_counter() - start
        peak = tracemalloc.get_traced_memory()[1] if measure_memory else 0
    finally:
        if measure_memory:
            tracemalloc.stop()
    return summary, elapsed, peak


def stored_results(database: Path) -> tuple[list[tuple], list[tuple]]:
    with closing(sqlite3.connect(database)) as connection:
        observations = connection.execute(
            "SELECT * FROM directory_observations ORDER BY observation_id"
        ).fetchall()
        audit = connection.execute("SELECT * FROM audit_events ORDER BY event_id").fetchall()
    return observations, audit


def main() -> None:
    timings: dict[int, list[float]] = {workers: [] for workers in WORKER_COUNTS}
    with TemporaryDirectory(prefix="autorecon-evidence-bench-") as scratch:
        folder = Path(scratch)
        assessment = prepare_input(folder)
        evidence_bytes = (folder / "evidence.jsonl").stat().st_size
        expected_summary, _, _ = run_import(folder, assessment, 1)
        assert expected_summary.accepted == RECORDS and expected_summary.rejected == 0
        expected_rows = stored_results(folder / "trial.sqlite3")

        for repeat in range(REPEATS):
            # Alternate order to reduce the effect of caching and other background work.
            order = WORKER_COUNTS if repeat % 2 == 0 else WORKER_COUNTS[::-1]
            for workers in order:
                summary, elapsed, _ = run_import(folder, assessment, workers)
                assert summary == expected_summary
                assert stored_results(folder / "trial.sqlite3") == expected_rows
                timings[workers].append(elapsed)

        print(f"{RECORDS} directory records, {evidence_bytes:,} input bytes, queue {QUEUE_SIZE}")
        print(f"{REPEATS} timed imports per mode; peak traced separately")
        for workers in WORKER_COUNTS:
            summary, _, peak = run_import(folder, assessment, workers, measure_memory=True)
            assert summary == expected_summary
            assert stored_results(folder / "trial.sqlite3") == expected_rows
            print(
                f"{workers} worker(s): median {median(timings[workers]):.4f} s, "
                f"peak Python allocations {peak / 1024:.1f} KiB"
            )
    print("Equivalent summaries, observation ordering, and audit ordering verified.")


if __name__ == "__main__":
    main()
