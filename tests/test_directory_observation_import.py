import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner, Result

from autorecon.cli import app
from autorecon.core.exceptions import AuthorizationError, StorageError
from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.storage.scope_review import RevisionReason, ScopeReview
from autorecon.utils.evidence_file import MAX_INPUT_BYTES

HOST = "app.example.test"
ORIGIN = f"https://{HOST}"
SOURCE = "external_inventory"
REFERENCE = "case-107"


@dataclass(frozen=True)
class Assessment:
    database: Path
    review: ScopeReview
    operator: UUID
    scope_id: UUID
    assessment_id: UUID
    expires_at: datetime
    observed_at: datetime

    def record(self, **changes: object) -> dict[str, object]:
        return {
            "schema_version": 1,
            "assessment_id": str(self.assessment_id),
            "scope_revision": 1,
            "target_url": ORIGIN,
            "path": "/docs/guide%20one/",
            "reported_status_code": 200,
            "reported_content_length": 512,
            "content_type": "text/html",
            "observed_at": self.observed_at.isoformat(),
            "source": SOURCE,
            "evidence_ref": REFERENCE,
        } | changes

    def invoke(self, path: Path, *options: str, assessment_id: UUID | None = None) -> Result:
        return CliRunner().invoke(
            app,
            [
                "directories",
                "import",
                "--scope-db",
                str(self.database),
                "--assessment-id",
                str(assessment_id or self.assessment_id),
                "--input",
                str(path),
                *options,
            ],
        )


@pytest.fixture
def assessment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Assessment:
    monkeypatch.chdir(tmp_path)
    for name in ("AUTORECON_CONFIG", "AUTORECON_DEFAULT_TIMEOUT"):
        monkeypatch.delenv(name, raising=False)
    database = tmp_path / "assessment.sqlite3"
    now = datetime.now(UTC).replace(microsecond=0)
    approved_at = now - timedelta(hours=1)
    expires_at = now + timedelta(hours=1)
    clock = Mock(return_value=approved_at)
    review = ScopeReview(database, clock=clock)
    operator = uuid4()
    rules = ScopeRules(
        domains=(DomainRule(name="example.test", include_subdomains=True),),
        excluded_domains=(DomainRule(name="excluded.example.test"),),
        networks=("2001:db8::/32",),
        web_origins=(
            ORIGIN,
            f"{ORIGIN}:8443",
            f"http://{HOST}:1",
            f"https://{HOST}:65535",
            "https://[2001:db8::7]",
        ),
    )
    scope = review.approve(operator, rules, acknowledged=True, expires_at=expires_at)
    assessment_id = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    clock.return_value = now
    return Assessment(
        database,
        review,
        operator,
        scope.scope_id,
        assessment_id,
        expires_at,
        now - timedelta(minutes=1),
    )


@pytest.fixture
def forbid_external_activity(monkeypatch: pytest.MonkeyPatch) -> Mock:
    attempted = Mock(side_effect=AssertionError("directory evidence performed external I/O"))
    for name in (
        "socket.getaddrinfo",
        "socket.gethostbyname",
        "socket.create_connection",
        "socket.socket.connect",
        "socket.socket.connect_ex",
        "http.client.HTTPConnection.connect",
        "httpx.Client.send",
        "httpx.AsyncClient.send",
        "urllib.request.urlopen",
        "subprocess.run",
        "subprocess.Popen",
    ):
        monkeypatch.setattr(name, attempted)
    return attempted


def write_evidence(path: Path, *records: dict[str, object] | str) -> Path:
    path.write_text(
        "\n".join(record if isinstance(record, str) else json.dumps(record) for record in records),
        encoding="utf-8",
    )
    return path


def stored_observations(database: Path) -> list[sqlite3.Row]:
    with closing(sqlite3.connect(database)) as connection:
        connection.row_factory = sqlite3.Row
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'directory_observations'"
        ).fetchone()
        if table is None:
            return []
        return connection.execute("SELECT * FROM directory_observations ORDER BY rowid").fetchall()


def test_directory_dry_run_and_import_preserve_provenance(
    assessment: Assessment, tmp_path: Path, forbid_external_activity: Mock
) -> None:
    original_url = f"https://{HOST.upper()}:443/docs/caf%c3%a9%20one/"
    path = write_evidence(
        tmp_path / "directories.jsonl",
        assessment.record(target_url=original_url, path="/docs/caf%C3%a9%20one/"),
    )
    before_bytes = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()
    before_files = set(tmp_path.iterdir())

    preview = assessment.invoke(path, "--authorized", "--dry-run", "--target", HOST)

    assert preview.exit_code == 0, preview.output
    assert "reported_found" in preview.output
    assert SOURCE in preview.output
    assert str(assessment.assessment_id) in preview.output
    assert assessment.database.read_bytes() == before_bytes
    assert assessment.review.audit_events() == before_audit
    assert set(tmp_path.iterdir()) == before_files
    assert stored_observations(assessment.database) == []

    result = assessment.invoke(path, "--authorized", "--target", ORIGIN)

    assert result.exit_code == 0, result.output
    [row] = stored_observations(assessment.database)
    assert (row["assessment_id"], row["scope_revision"], row["hostname"]) == (
        str(assessment.assessment_id),
        1,
        HOST,
    )
    assert row["original_url"] == original_url
    assert row["original_path"] == "/docs/caf%C3%a9%20one/"
    assert row["normalized_path"] == "/docs/caf%C3%A9%20one/"
    assert row["normalized_url"] in {
        f"{ORIGIN}/docs/caf%C3%A9%20one/",
        f"{ORIGIN}:443/docs/caf%C3%A9%20one/",
    }
    assert (row["reported_status_code"], row["reported_content_length"], row["content_type"]) == (
        200,
        512,
        "text/html",
    )
    assert (row["classification"], row["source"], row["evidence_ref"]) == (
        "reported_found",
        SOURCE,
        REFERENCE,
    )
    assert datetime.fromisoformat(row["observed_at"]) == assessment.observed_at
    assert datetime.fromisoformat(row["imported_at"]) >= assessment.observed_at
    [event] = assessment.review.audit_events()[len(before_audit) :]
    assert (event.kind, event.reason, event.allowed, event.revision) == (
        "directory_import",
        "directory_observation_accepted",
        True,
        1,
    )
    assert event.assessment_id == str(assessment.assessment_id)
    for private_value in (HOST, SOURCE, REFERENCE, "/docs/caf%C3%a9%20one/"):
        assert private_value not in repr(event)
    forbid_external_activity.assert_not_called()


def test_reported_statuses_and_explicit_ports_remain_external(
    assessment: Assessment, tmp_path: Path
) -> None:
    statuses = (
        (204, "reported_found"),
        (302, "reported_redirect"),
        (403, "reported_forbidden"),
        (410, "reported_not_found"),
        (500, "reported_error"),
        (101, "unknown"),
        (None, "unknown"),
    )
    origins = (f"http://{HOST}:1", f"https://{HOST}:65535", "https://[2001:db8::7]")
    records = [
        assessment.record(
            target_url=origins[index % len(origins)],
            path=f"/entry-{index}",
            reported_status_code=code,
        )
        for index, (code, _) in enumerate(statuses)
    ]
    records[-1].pop("reported_status_code")
    records[-1].pop("reported_content_length")
    records[-1].pop("content_type")
    records[-1].pop("evidence_ref")
    path = write_evidence(tmp_path / "directories.jsonl", *records)

    result = assessment.invoke(path, "--authorized")

    assert result.exit_code == 0, result.output
    rows = stored_observations(assessment.database)
    assert [(row["reported_status_code"], row["classification"]) for row in rows] == list(statuses)
    assert [row["hostname"] for row in rows[:3]] == [HOST, HOST, "2001:db8::7"]
    for field in ("reported_content_length", "content_type", "evidence_ref"):
        assert rows[-1][field] is None


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": 2},
        {"schema_version": True},
        {"assessment_id": "bad-uuid"},
        {"scope_revision": "1"},
        {"scope_revision": 2},
        {"target_url": "https://outside.test/"},
        {"target_url": "https://excluded.example.test/"},
        {"target_url": f"http://{HOST}"},
        {"target_url": f"ftp://{HOST}"},
        {"target_url": f"https://user:password@{HOST}"},
        {"target_url": f"https://{HOST}:0"},
        {"target_url": f"https://{HOST}:65536"},
        {"target_url": f"https://{HOST}:abc"},
        {"target_url": f"https://{HOST}/different"},
        {"target_url": f"https://{HOST}?raw-secret-marker"},
        {"target_url": f"https://{HOST}#raw-secret-marker"},
        {"target_url": f"https://{HOST}\n/"},
        {"path": "relative/path"},
        {"path": "/one//two"},
        {"path": "/one/./two"},
        {"path": "/one/../two"},
        {"path": "/one/.%2E/two"},
        {"path": "/one/%2ftwo"},
        {"path": "/one/%5Ctwo"},
        {"path": "/one\\two"},
        {"path": "/one/%252e%252e/two"},
        {"path": "/one/%GG"},
        {"path": "/one/%0"},
        {"path": "/one/%00"},
        {"path": "/one/%0a"},
        {"path": "/one/%C0%AF"},
        {"path": "/one/%EF%BC%8Ftwo"},
        {"path": "/one\ttwo"},
        {"path": "/one?raw-secret-marker"},
        {"path": "/one#raw-secret-marker"},
        {"path": "/" + "x" * 2048},
        {"target_url": f"https://{HOST}/" + "x" * 5000},
        {"reported_status_code": 99},
        {"reported_status_code": 600},
        {"reported_status_code": "200"},
        {"reported_status_code": True},
        {"reported_content_length": -1},
        {"reported_content_length": 2**63},
        {"content_type": "not a media type"},
        {"content_type": "text/html; token=raw-secret-marker"},
        {"source": "x" * 65},
        {"evidence_ref": "https://example.test/private"},
        {"observed_at": "2026-12-10T12:00:00"},
        {"observed_at": 1_770_000_000},
        {"unrecognized": "raw-secret-marker"},
    ],
)
def test_invalid_record_is_rejected_with_redacted_audit(
    assessment: Assessment, tmp_path: Path, changes: dict[str, object]
) -> None:
    path = write_evidence(tmp_path / "directories.jsonl", assessment.record(**changes))

    result = assessment.invoke(path, "--authorized")

    assert result.exit_code == 2, result.output
    assert "raw-secret-marker" not in result.output
    assert stored_observations(assessment.database) == []
    event = assessment.review.audit_events()[-1]
    assert event.kind == "directory_import" and event.allowed is False
    assert "raw-secret-marker" not in repr(event)


def test_mixed_batch_commits_valid_records_once_and_redacts_rejections(
    assessment: Assessment, tmp_path: Path
) -> None:
    missing = assessment.record()
    del missing["path"]
    repeated_key = '{"path":"/replacement",' + json.dumps(assessment.record())[1:]
    path = write_evidence(
        tmp_path / "directories.jsonl",
        assessment.record(),
        assessment.record(),
        "malformed JSON raw-secret-marker",
        missing,
        repeated_key,
        assessment.record(assessment_id=str(uuid4())),
        assessment.record(observed_at=(assessment.expires_at + timedelta(hours=1)).isoformat()),
    )
    before_bytes = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()

    preview = assessment.invoke(path, "--authorized", "--dry-run")

    assert preview.exit_code == 2, preview.output
    assert assessment.database.read_bytes() == before_bytes
    assert assessment.review.audit_events() == before_audit

    result = assessment.invoke(path, "--authorized")

    assert result.exit_code == 2, result.output
    assert "raw-secret-marker" not in preview.output + result.output
    original_rows = [tuple(row) for row in stored_observations(assessment.database)]
    assert len(original_rows) == 1
    events = assessment.review.audit_events()[len(before_audit) :]
    assert events[1].reason == "duplicate_directory_observation"
    assert [event.allowed for event in events] == [True, True, False, False, False, False, False]
    assert events[-2].reason == "assessment_mismatch"
    assert all(event.assessment_id == str(assessment.assessment_id) for event in events)

    result = assessment.invoke(path, "--authorized")

    assert result.exit_code == 2, result.output
    assert [tuple(row) for row in stored_observations(assessment.database)] == original_rows


def test_same_evidence_can_be_stored_for_two_assessments_without_leaking_scope(
    assessment: Assessment, tmp_path: Path
) -> None:
    second = assessment.review.open_assessment(
        assessment.scope_id, assessment.operator, revision=1, acknowledged=True
    )
    path = write_evidence(
        tmp_path / "directories.jsonl",
        assessment.record(),
        assessment.record(assessment_id=str(second)),
    )

    first_result = assessment.invoke(path, "--authorized")
    second_result = assessment.invoke(path, "--authorized", assessment_id=second)

    assert first_result.exit_code == second_result.exit_code == 2
    rows = stored_observations(assessment.database)
    assert [row["assessment_id"] for row in rows] == [str(assessment.assessment_id), str(second)]
    events = [
        event for event in assessment.review.audit_events() if event.kind == "directory_import"
    ]
    assert [(event.assessment_id, event.allowed) for event in events] == [
        (str(assessment.assessment_id), True),
        (str(assessment.assessment_id), False),
        (str(second), False),
        (str(second), True),
    ]


def test_original_revision_remains_authoritative_after_scope_edit(
    assessment: Assessment, tmp_path: Path
) -> None:
    later = "https://later.example.test"
    assessment.review.revise(
        assessment.scope_id,
        assessment.operator,
        ScopeRules(domains=(DomainRule(name="later.example.test"),), web_origins=(later,)),
        previous_revision=1,
        acknowledged=True,
        expires_at=assessment.expires_at,
        reason=RevisionReason.SCOPE_CHANGED,
    )
    path = write_evidence(
        tmp_path / "directories.jsonl", assessment.record(), assessment.record(target_url=later)
    )

    result = assessment.invoke(path, "--authorized")

    assert result.exit_code == 2, result.output
    [row] = stored_observations(assessment.database)
    assert (row["hostname"], row["scope_revision"]) == (HOST, 1)
    events = assessment.review.audit_events()[-2:]
    assert [event.revision for event in events] == [1, 1]
    assert events[-1].reason in {"outside_scope", "unapproved_origin"}


def test_command_requires_acknowledgement_and_active_assessment(
    assessment: Assessment, tmp_path: Path
) -> None:
    path = write_evidence(tmp_path / "directories.jsonl", assessment.record())
    before_bytes = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()

    missing = assessment.invoke(path, "--dry-run")
    unknown = assessment.invoke(path, "--authorized", "--dry-run", assessment_id=uuid4())
    expired = ScopeReview(assessment.database, clock=lambda: assessment.expires_at, read_only=True)

    assert missing.exit_code == 2 and "--authorized" in missing.output
    assert unknown.exit_code == 1, unknown.output
    with pytest.raises(AuthorizationError):
        expired.import_directory_observations(
            assessment.assessment_id, (json.dumps(assessment.record()),), dry_run=True
        )
    assert assessment.database.read_bytes() == before_bytes
    assert assessment.review.audit_events() == before_audit


def test_optional_origin_restricts_evidence_to_the_exact_port(
    assessment: Assessment, tmp_path: Path
) -> None:
    path = write_evidence(
        tmp_path / "directories.jsonl", assessment.record(target_url=f"{ORIGIN}:8443")
    )

    result = assessment.invoke(path, "--authorized", "--target", ORIGIN)

    assert result.exit_code == 2, result.output
    assert stored_observations(assessment.database) == []


@pytest.mark.parametrize("mode", [(), ("--dry-run",)])
def test_empty_file_has_no_database_or_audit_changes(
    assessment: Assessment, tmp_path: Path, mode: tuple[str, ...]
) -> None:
    path = write_evidence(tmp_path / "directories.jsonl")
    before_bytes = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()

    result = assessment.invoke(path, "--authorized", *mode)

    assert result.exit_code == 0, result.output
    assert assessment.database.read_bytes() == before_bytes
    assert assessment.review.audit_events() == before_audit


@pytest.mark.parametrize("overflow", ["bytes", "rows"])
def test_file_limits_are_enforced_before_storage(
    assessment: Assessment, tmp_path: Path, overflow: str
) -> None:
    path = tmp_path / "directories.jsonl"
    path.write_bytes(b"x" * (MAX_INPUT_BYTES + 1) if overflow == "bytes" else b"{}\n" * 1001)
    before_bytes = assessment.database.read_bytes()

    result = assessment.invoke(path, "--authorized")

    assert result.exit_code == 2, result.output
    assert "exceeds" in result.output.casefold()
    assert assessment.database.read_bytes() == before_bytes


def test_failed_audit_rolls_back_first_import_and_schema(assessment: Assessment) -> None:
    with closing(sqlite3.connect(assessment.database)) as connection, connection:
        connection.execute(
            """
            CREATE TRIGGER fail_directory_audit BEFORE INSERT ON audit_events
            WHEN NEW.kind = 'directory_import' AND NEW.allowed = 0
            BEGIN SELECT RAISE(ABORT, 'test rollback'); END
            """
        )
    before_bytes = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()

    with pytest.raises(StorageError):
        assessment.review.import_directory_observations(
            assessment.assessment_id, (json.dumps(assessment.record()), "invalid json")
        )

    assert assessment.database.read_bytes() == before_bytes
    assert assessment.review.audit_events() == before_audit
    assert stored_observations(assessment.database) == []


def test_dry_run_rejects_wal_without_creating_sidecars(
    assessment: Assessment, tmp_path: Path, forbid_external_activity: Mock
) -> None:
    with closing(sqlite3.connect(assessment.database)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    path = write_evidence(tmp_path / "directories.jsonl", assessment.record())
    before_bytes = assessment.database.read_bytes()
    before_files = set(tmp_path.iterdir())

    result = assessment.invoke(path, "--authorized", "--dry-run")

    assert result.exit_code == 1, result.output
    assert "rollback-journal SQLite database" in result.output
    assert assessment.database.read_bytes() == before_bytes
    assert set(tmp_path.iterdir()) == before_files
    forbid_external_activity.assert_not_called()
