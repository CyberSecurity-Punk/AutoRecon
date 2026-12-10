import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from autorecon.cli import app
from autorecon.core.exceptions import AuthorizationError, StorageError
from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.storage.scope_review import RevisionReason, ScopeReview
from autorecon.utils.evidence_file import MAX_INPUT_BYTES

HOST = "app.example.test"
SOURCE = "external_inventory"
REFERENCE = "case-102"


@dataclass(frozen=True)
class Assessment:
    database: Path
    review: ScopeReview
    clock: Mock
    operator: UUID
    scope_id: UUID
    assessment_id: UUID
    approved_at: datetime
    expires_at: datetime
    observed_at: datetime

    def record(self, **changes: object) -> dict[str, object]:
        return {
            "schema_version": 1,
            "assessment_id": str(self.assessment_id),
            "scope_revision": 1,
            "target": HOST,
            "port": 443,
            "protocol": "tcp",
            "state": "open",
            "observed_at": self.observed_at.isoformat(),
            "source": SOURCE,
            "evidence_ref": REFERENCE,
        } | changes

    def cli(self, path: Path, *options: str) -> list[str]:
        return [
            "ports",
            "import",
            "--scope-db",
            str(self.database),
            "--assessment-id",
            str(self.assessment_id),
            "--input",
            str(path),
            *options,
        ]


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
        networks=("192.0.2.0/24", "2001:db8::/32"),
        excluded_networks=("192.0.2.128/25",),
    )
    revision = review.approve(operator, rules, acknowledged=True, expires_at=expires_at)
    assessment_id = review.open_assessment(
        revision.scope_id, operator, revision=1, acknowledged=True
    )
    clock.return_value = now
    return Assessment(
        database,
        review,
        clock,
        operator,
        revision.scope_id,
        assessment_id,
        approved_at,
        expires_at,
        now - timedelta(minutes=1),
    )


def stored_observations(database: Path) -> list[sqlite3.Row]:
    with closing(sqlite3.connect(database)) as connection:
        connection.row_factory = sqlite3.Row
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'port_observations'"
        ).fetchone()
        return (
            connection.execute("SELECT * FROM port_observations ORDER BY rowid").fetchall()
            if table
            else []
        )


def write_evidence(path: Path, *records: dict[str, object] | str) -> Path:
    lines = (record if isinstance(record, str) else json.dumps(record) for record in records)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


@pytest.fixture
def forbid_external_activity(monkeypatch: pytest.MonkeyPatch) -> Mock:
    attempted = Mock(side_effect=AssertionError("offline port evidence performed external I/O"))
    for name in (
        "socket.getaddrinfo",
        "socket.gethostbyname",
        "socket.create_connection",
        "socket.socket.connect",
        "socket.socket.connect_ex",
        "httpx.Client.send",
        "subprocess.run",
        "subprocess.Popen",
    ):
        monkeypatch.setattr(name, attempted)
    return attempted


def test_legacy_database_dry_run_validates_then_import_preserves_evidence(
    assessment: Assessment, tmp_path: Path, forbid_external_activity: Mock
) -> None:
    with closing(sqlite3.connect(assessment.database)) as connection, connection:
        connection.execute("DROP TABLE IF EXISTS port_observations")
    input_file = write_evidence(
        tmp_path / "ports.jsonl",
        assessment.record(port=1, state="open"),
        assessment.record(target="192.0.2.7", port=65535, state="closed"),
        assessment.record(target="2001:db8::7", port=80, state="filtered", source="records-2"),
        assessment.record(port=22, state="unknown"),
    )
    original = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()
    before_files = set(tmp_path.iterdir())
    runner = CliRunner()
    args = assessment.cli(input_file, "--authorized")

    preview = runner.invoke(app, [*args, "--dry-run"])
    assert preview.exit_code == 0, preview.output
    assert assessment.database.read_bytes() == original
    assert assessment.review.audit_events() == before_audit
    assert set(tmp_path.iterdir()) == before_files
    assert stored_observations(assessment.database) == []

    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    for value in (
        "open",
        "closed",
        "filtered",
        "unknown",
        str(assessment.assessment_id),
        SOURCE,
        "records-2",
    ):
        assert value.casefold() in result.output.casefold()
    rows = stored_observations(assessment.database)
    assert [(row["target"], row["port"], row["state"]) for row in rows] == [
        (HOST, 1, "open"),
        ("192.0.2.7", 65535, "closed"),
        ("2001:db8::7", 80, "filtered"),
        (HOST, 22, "unknown"),
    ]
    for row in rows:
        assert row["assessment_id"] == str(assessment.assessment_id)
        assert row["scope_revision"] == 1
        assert row["protocol"] == "tcp"
        assert row["evidence_ref"] == REFERENCE
        assert datetime.fromisoformat(row["observed_at"]) == assessment.observed_at
        assert datetime.fromisoformat(row["imported_at"]) >= assessment.observed_at
    events = assessment.review.audit_events()[len(before_audit) :]
    assert len(events) == 4
    for event in events:
        assert (event.kind, event.reason, event.allowed) == (
            "port_import",
            "port_observation_accepted",
            True,
        )
        assert event.assessment_id == str(assessment.assessment_id)
        assert event.scope_id == str(assessment.scope_id)
        assert event.revision == 1
        for evidence_value in (HOST, SOURCE, REFERENCE):
            assert evidence_value not in repr(event)
    forbid_external_activity.assert_not_called()


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"assessment_id": "not-a-uuid"}, None),
        ({"schema_version": 2}, None),
        ({"schema_version": True}, None),
        ({"scope_revision": "1"}, None),
        ({"port": 0}, "invalid_port"),
        ({"port": 65536}, "invalid_port"),
        ({"port": "443"}, "invalid_port"),
        ({"port": 443.0}, "invalid_port"),
        ({"port": True}, "invalid_port"),
        ({"protocol": "udp"}, "invalid_protocol"),
        ({"state": "reachable"}, "invalid_state"),
        ({"observed_at": "not-a-date"}, "invalid_observed_at"),
        ({"observed_at": "2026-01-01T12:00:00"}, "invalid_observed_at"),
        ({"observed_at": 1770000000}, "invalid_observed_at"),
        ({"source": "[unsafe source]"}, None),
        ({"evidence_ref": "https://example.test/case#secret"}, None),
        ({"unrecognized": "raw-secret-marker"}, None),
        ({"target": "https://app.example.test/"}, None),
        ({"target": "192.0.2.0/24"}, None),
        ({"target": "outside.test"}, "outside_scope"),
        ({"target": "excluded.example.test"}, "outside_scope"),
        ({"target": "192.0.2.130"}, "outside_scope"),
        ({"scope_revision": 2}, "scope_revision_mismatch"),
    ],
)
def test_invalid_or_out_of_scope_cli_records_are_rejected(
    assessment: Assessment, tmp_path: Path, changes: dict[str, object], reason: str | None
) -> None:
    input_file = write_evidence(tmp_path / "ports.jsonl", assessment.record(**changes))
    result = CliRunner().invoke(app, assessment.cli(input_file, "--authorized"))
    assert result.exit_code == 2, result.output
    assert "raw-secret-marker" not in result.output
    assert stored_observations(assessment.database) == []
    event = assessment.review.audit_events()[-1]
    assert event.kind == "port_import"
    assert event.allowed is False
    if reason is not None:
        assert event.reason == reason


def test_mixed_batch_explains_rejections_and_persists_only_valid_records(
    assessment: Assessment, tmp_path: Path
) -> None:
    missing = assessment.record()
    del missing["port"]
    duplicate_key = '{"port": 443, ' + json.dumps(assessment.record())[1:]
    input_file = write_evidence(
        tmp_path / "ports.jsonl",
        assessment.record(),
        "not JSON with a raw-secret-marker",
        missing,
        duplicate_key,
        assessment.record(assessment_id=str(uuid4())),
    )
    runner = CliRunner()
    args = assessment.cli(input_file, "--authorized", "--target", HOST)
    before = assessment.database.read_bytes()
    before_audit = assessment.review.audit_events()
    preview = runner.invoke(app, [*args, "--dry-run"])
    assert preview.exit_code == 2, preview.output
    assert "assessment" in preview.output.casefold()
    assert assessment.database.read_bytes() == before
    assert assessment.review.audit_events() == before_audit

    result = runner.invoke(app, args)
    assert result.exit_code == 2, result.output
    assert "raw-secret-marker" not in preview.output + result.output
    assert len(stored_observations(assessment.database)) == 1
    events = assessment.review.audit_events()[len(before_audit) :]
    assert [event.allowed for event in events] == [True, False, False, False, False]
    assert events[-2].reason == "invalid_json"
    assert events[-1].reason == "assessment_mismatch"
    assert all(event.assessment_id == str(assessment.assessment_id) for event in events)


def test_import_uses_original_revision_despite_later_scope(
    assessment: Assessment, tmp_path: Path
) -> None:
    assessment.review.revise(
        assessment.scope_id,
        assessment.operator,
        ScopeRules(networks=("198.51.100.0/24",)),
        previous_revision=1,
        acknowledged=True,
        expires_at=assessment.expires_at,
        reason=RevisionReason.SCOPE_CHANGED,
    )
    input_file = write_evidence(
        tmp_path / "ports.jsonl",
        assessment.record(),
        assessment.record(target="198.51.100.7"),
    )
    result = CliRunner().invoke(app, assessment.cli(input_file, "--authorized"))
    assert result.exit_code == 2, result.output
    assert [row["target"] for row in stored_observations(assessment.database)] == [HOST]
    events = [event for event in assessment.review.audit_events() if event.kind == "port_import"]
    assert [event.revision for event in events] == [1, 1]
    assert events[-1].reason == "outside_scope"


def test_duplicates_normalize_target_and_timestamp_and_preserve_distinct_provenance(
    assessment: Assessment, tmp_path: Path
) -> None:
    same_instant = assessment.observed_at.astimezone(timezone(timedelta(hours=5, minutes=30)))
    input_file = write_evidence(
        tmp_path / "ports.jsonl",
        assessment.record(),
        assessment.record(target=HOST.upper(), observed_at=same_instant.isoformat()),
        assessment.record(evidence_ref="case-103"),
    )
    runner = CliRunner()
    args = assessment.cli(input_file, "--authorized")
    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    before = [tuple(row) for row in stored_observations(assessment.database)]
    assert len(before) == 2
    assert assessment.review.audit_events()[-2].reason == "duplicate_port_observation"

    original = assessment.database.read_bytes()
    preview = runner.invoke(app, [*args, "--dry-run"])
    assert preview.exit_code == 0, preview.output
    assert "duplicate" in preview.output.casefold()
    assert assessment.database.read_bytes() == original
    repeat = runner.invoke(app, args)
    assert repeat.exit_code == 0, repeat.output
    assert [tuple(row) for row in stored_observations(assessment.database)] == before
    assert [event.reason for event in assessment.review.audit_events()[-3:]] == [
        "duplicate_port_observation"
    ] * 3


def test_cli_requires_authorization_and_rejects_expired_approval(
    assessment: Assessment, tmp_path: Path
) -> None:
    input_file = write_evidence(tmp_path / "ports.jsonl", assessment.record())
    runner = CliRunner()
    args = assessment.cli(input_file, "--dry-run")
    original = assessment.database.read_bytes()
    unauthorized = runner.invoke(app, args)
    assert unauthorized.exit_code == 2, unauthorized.output
    assert "--authorized" in unauthorized.output

    expired = ScopeReview(assessment.database, clock=lambda: assessment.expires_at, read_only=True)
    with pytest.raises(AuthorizationError):
        expired.import_port_observations(
            assessment.assessment_id, (json.dumps(assessment.record()),), dry_run=True
        )
    assert assessment.database.read_bytes() == original

    assessment.clock.return_value = assessment.approved_at - timedelta(hours=2)
    earlier_scope = assessment.review.approve(
        assessment.operator,
        ScopeRules(domains=(DomainRule(name=HOST),)),
        acknowledged=True,
        expires_at=assessment.approved_at,
    )
    expired_assessment = assessment.review.open_assessment(
        earlier_scope.scope_id, assessment.operator, revision=1, acknowledged=True
    )
    before = assessment.database.read_bytes()
    expired_cli = assessment.cli(input_file, "--dry-run", "--authorized")
    expired_cli[expired_cli.index("--assessment-id") + 1] = str(expired_assessment)
    result = runner.invoke(app, expired_cli)
    assert result.exit_code == 1, result.output
    assert "Authorization or scope validation failed." in result.output
    assert assessment.database.read_bytes() == before


@pytest.mark.parametrize("mode", [(), ("--dry-run",)])
def test_empty_file_is_a_success_without_evidence_or_audit(
    assessment: Assessment, tmp_path: Path, mode: tuple[str, ...]
) -> None:
    path = write_evidence(tmp_path / "ports.jsonl")
    events = assessment.review.audit_events()
    result = CliRunner().invoke(app, assessment.cli(path, "--authorized", *mode))
    assert result.exit_code == 0, result.output
    assert stored_observations(assessment.database) == []
    assert assessment.review.audit_events() == events


@pytest.mark.parametrize("overflow", ["bytes", "records"])
def test_file_reader_bounds_input_before_writing(
    assessment: Assessment, tmp_path: Path, overflow: str
) -> None:
    path = tmp_path / "ports.jsonl"
    if overflow == "bytes":
        path.write_bytes(b"x" * (MAX_INPUT_BYTES + 1))
    else:
        path.write_text("{}\n" * 1_001, encoding="utf-8")
    original = assessment.database.read_bytes()
    result = CliRunner().invoke(app, assessment.cli(path, "--authorized"))
    assert result.exit_code == 2, result.output
    assert "exceeds" in result.output.casefold()
    assert assessment.database.read_bytes() == original


def test_audit_failure_rolls_back_evidence_and_prior_audit_in_batch(
    assessment: Assessment,
) -> None:
    with closing(sqlite3.connect(assessment.database)) as connection, connection:
        connection.execute(
            """
            CREATE TRIGGER fail_port_audit BEFORE INSERT ON audit_events
            WHEN NEW.kind = 'port_import' AND NEW.allowed = 0
            BEGIN SELECT RAISE(ABORT, 'test failure'); END
            """
        )
    before = assessment.review.audit_events()
    original = assessment.database.read_bytes()
    with pytest.raises(StorageError):
        assessment.review.import_port_observations(
            assessment.assessment_id, (json.dumps(assessment.record()), "invalid JSON")
        )
    assert assessment.review.audit_events() == before
    assert stored_observations(assessment.database) == []
    assert assessment.database.read_bytes() == original


def test_dry_run_rejects_wal_without_creating_sidecars(
    assessment: Assessment, tmp_path: Path, forbid_external_activity: Mock
) -> None:
    with closing(sqlite3.connect(assessment.database)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    path = write_evidence(tmp_path / "ports.jsonl", assessment.record())
    original = assessment.database.read_bytes()
    initial_files = set(tmp_path.iterdir())

    result = CliRunner().invoke(app, assessment.cli(path, "--authorized", "--dry-run"))

    assert result.exit_code == 1, result.output
    assert "rollback-journal SQLite database" in result.output
    assert assessment.database.read_bytes() == original
    assert set(tmp_path.iterdir()) == initial_files
    forbid_external_activity.assert_not_called()
