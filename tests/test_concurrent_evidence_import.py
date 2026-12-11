import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from shutil import copyfile
from threading import get_ident
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from autorecon.cli import app
from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.storage import scope_review
from autorecon.storage.scope_review import ScopeReview

HOST = "app.example.test"
ORIGIN = f"https://{HOST}"
NOW = datetime.now(UTC).replace(microsecond=0)


@pytest.fixture
def assessment(tmp_path: Path) -> tuple[Path, UUID]:
    path = tmp_path / "baseline.sqlite3"
    review = ScopeReview(path, clock=lambda: NOW)
    operator = uuid4()
    scope = review.approve(
        operator,
        ScopeRules(
            domains=(DomainRule(name="example.test", include_subdomains=True),),
            excluded_domains=(DomainRule(name="excluded.example.test"),),
            networks=("192.0.2.0/24",),
            web_origins=(ORIGIN,),
        ),
        acknowledged=True,
        expires_at=NOW + timedelta(days=1),
    )
    return path, review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)


def _port_record(assessment_id: UUID) -> dict[str, object]:
    return {
        "schema_version": 1,
        "assessment_id": str(assessment_id),
        "scope_revision": 1,
        "target": HOST,
        "port": 443,
        "protocol": "tcp",
        "state": "open",
        "observed_at": NOW.isoformat(),
        "source": "fixture",
    }


def test_concurrent_workflows_match_serial_rows_and_audits(
    assessment: tuple[Path, UUID],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baseline, assessment_id = assessment
    main_thread = get_ident()
    worker_threads: set[int] = set()
    audit_threads: set[int] = set()
    original_parse = scope_review.parse_directory_observation

    def parse_directory(raw: str):
        worker_threads.add(get_ident())
        return original_parse(raw)

    monkeypatch.setattr(scope_review, "parse_directory_observation", parse_directory)

    def run_imports(workers: int):
        path = tmp_path / f"workers-{workers}.sqlite3"
        copyfile(baseline, path)
        review = ScopeReview(path, clock=lambda: NOW, initialize=False)
        original_event = review._event

        def log_event(*args, **kwargs):
            audit_threads.add(get_ident())
            return original_event(*args, **kwargs)

        monkeypatch.setattr(review, "_event", log_event)
        options = {"workers": workers, "queue_size": 2}
        ports = _port_record(assessment_id)
        directory = {
            key: value
            for key, value in ports.items()
            if key not in {"port", "protocol", "state", "target"}
        } | {"target_url": ORIGIN, "path": "/docs", "reported_status_code": 200}
        http = json.dumps(
            {
                "hostname": HOST,
                "scheme": "https",
                "outcome": "reachable",
                "http_status": 403,
                "observed_at": NOW.isoformat(),
                "dns_answers": ["192.0.2.10"],
                "expected_ip": "192.0.2.10",
                "observed_peer": "192.0.2.10",
            }
        )
        summaries = (
            review.import_hostnames(
                assessment_id,
                "example.test",
                iter((HOST, "excluded.example.test", HOST)),
                source="fixture",
                **options,
            ),
            review.import_http_observations(
                assessment_id,
                "example.test",
                iter((http, "invalid")),
                source="fixture",
                **options,
            ),
            review.import_port_observations(
                assessment_id,
                map(json.dumps, (ports, ports | {"scope_revision": 2}, ports)),
                **options,
            ),
            review.import_directory_observations(
                assessment_id,
                map(json.dumps, (directory, directory | {"path": "/.."}, directory)),
                **options,
            ),
        )
        with closing(sqlite3.connect(path)) as connection:
            rows = tuple(
                connection.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
                for table in (
                    "hostname_findings",
                    "hostname_observations",
                    "http_observations",
                    "port_observations",
                    "directory_observations",
                    "audit_events",
                )
            )
        return summaries, rows

    sequential = run_imports(1)
    assert worker_threads == {main_thread}
    worker_threads.clear()
    assert run_imports(4) == sequential
    assert worker_threads and main_thread not in worker_threads
    assert audit_threads == {main_thread}
    summaries, rows = sequential
    assert [summary.rejected for summary in summaries] == [1, 1, 1, 1]
    assert [len(table) for table in rows[:-1]] == [1, 1, 1, 1, 1]


@pytest.mark.parametrize("failure", ["worker", "encoding", "record_size", "batch_size"])
def test_cli_late_failure_rolls_back_and_redacts(
    assessment: tuple[Path, UUID],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    database, assessment_id = assessment
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AUTORECON_EVIDENCE_WORKERS", "4")
    monkeypatch.setenv("AUTORECON_EVIDENCE_QUEUE_SIZE", "1")
    monkeypatch.delenv("AUTORECON_CONFIG", raising=False)
    path = tmp_path / "input.jsonl"
    line = json.dumps(_port_record(assessment_id)).encode()
    stored: list[int] = []
    original_save = ScopeReview._save_port_observation

    def save(*args):
        stored.append(get_ident())
        return original_save(*args)

    monkeypatch.setattr(ScopeReview, "_save_port_observation", staticmethod(save))
    tail = b"private-value"
    if failure == "worker":
        original_parse = scope_review.parse_port_observation

        def parse(raw: str):
            if raw == "private-value":
                raise RuntimeError(raw)
            return original_parse(raw)

        monkeypatch.setattr(scope_review, "parse_port_observation", parse)
    elif failure == "encoding":
        tail += b"\xff"
    elif failure == "record_size":
        monkeypatch.setenv("AUTORECON_EVIDENCE_RECORD_BYTES", str(len(line)))
        tail *= len(line)
    else:
        monkeypatch.setenv("AUTORECON_EVIDENCE_BATCH_RECORDS", "1")
    path.write_bytes(line + b"\n" + tail)

    original = database.read_bytes()
    result = CliRunner().invoke(
        app,
        [
            "ports",
            "import",
            "--scope-db",
            str(database),
            "--assessment-id",
            str(assessment_id),
            "--authorized",
            "--input",
            str(path),
        ],
    )
    assert result.exit_code == (1 if failure == "worker" else 2), result.output
    assert "private-value" not in result.output
    assert stored == [get_ident()]
    assert database.read_bytes() == original


def test_parallel_cli_dry_run_preserves_database(
    assessment: tuple[Path, UUID], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, assessment_id = assessment
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AUTORECON_CONFIG", raising=False)
    monkeypatch.setenv("AUTORECON_EVIDENCE_WORKERS", "4")
    path = tmp_path / "input.jsonl"
    row = json.dumps(_port_record(assessment_id))
    path.write_text(f"{row}\n{row}\n", encoding="utf-8")
    original = database.read_bytes()
    result = CliRunner().invoke(
        app,
        [
            "ports",
            "import",
            "--scope-db",
            str(database),
            "--assessment-id",
            str(assessment_id),
            "--authorized",
            "--input",
            str(path),
            "--dry-run",
        ],
    )
    assert result.exit_code == 0, result.output
    assert "Dry run of externally supplied" in result.output
    assert database.read_bytes() == original


def test_late_input_failure_rolls_back_legacy_schema_initialization(
    assessment: tuple[Path, UUID], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database, assessment_id = assessment
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AUTORECON_CONFIG", raising=False)
    monkeypatch.setenv("AUTORECON_EVIDENCE_WORKERS", "4")
    monkeypatch.setenv("AUTORECON_EVIDENCE_QUEUE_SIZE", "1")
    with closing(sqlite3.connect(database)) as connection:
        connection.execute("DROP TABLE http_observations")
    path = tmp_path / "hostnames.txt"
    path.write_bytes(HOST.encode() + b"\n\xff")
    original = database.read_bytes()

    result = CliRunner().invoke(
        app,
        [
            "subdomains",
            "--target",
            "example.test",
            "--scope-db",
            str(database),
            "--assessment-id",
            str(assessment_id),
            "--authorized",
            "--input",
            str(path),
        ],
    )

    assert result.exit_code == 2, result.output
    assert "Could not read the local UTF-8 evidence file." in result.output
    assert database.read_bytes() == original
