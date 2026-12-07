import re
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from autorecon.cli import app
from autorecon.core.exceptions import (
    AuthorizationError,
    ConfigurationError,
    ScopeViolationError,
    StorageError,
)
from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.models.hostnames import HostnameImportSummary
from autorecon.modules.subdomains.service import read_hostname_file
from autorecon.storage.scope_review import RevisionReason, ScopeReview
from autorecon.utils.evidence_file import MAX_INPUT_BYTES


@pytest.fixture
def assessment(tmp_path: Path) -> tuple[ScopeReview, Path, UUID]:
    database = tmp_path / "assessment.sqlite3"
    review = ScopeReview(database)
    operator = uuid4()
    rules = ScopeRules(
        domains=(
            DomainRule(name="example.test", include_subdomains=True),
            DomainRule(name="other.test", include_subdomains=True),
        ),
        excluded_domains=(DomainRule(name="excluded.example.test"),),
    )
    scope = review.approve(
        operator, rules, acknowledged=True, expires_at=datetime.now(UTC) + timedelta(days=1)
    )
    return (
        review,
        database,
        review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True),
    )


def test_import_deduplicates_and_audits_denials(assessment: tuple[ScopeReview, Path, UUID]) -> None:
    review, database, assessment_id = assessment
    values = (
        "API.Example.Test.",
        "api.example.test",
        "excluded.example.test",
        "example.test.attacker.test",
        "api.other.test",
        "example.test",
        "https://user:secret@example.test",
        "192.0.2.10",
    )
    assert review.import_hostnames(
        assessment_id, "EXAMPLE.Test.", values, source="asset-export"
    ) == HostnameImportSummary(8, 1, 6, 1)
    assert review.import_hostnames(
        assessment_id, "example.test", values[:1], source="asset-export"
    ) == HostnameImportSummary(1, 0, 0, 1)
    assert review.import_hostnames(
        assessment_id, "example.test", values[:1], source="inventory"
    ) == HostnameImportSummary(1, 0, 0, 1)

    reopened = ScopeReview(database, read_only=True)
    records = reopened.hostname_observations(assessment_id)
    assert {record.hostname for record in records} == {"api.example.test"}
    assert {record.source for record in records} == {"asset-export", "inventory"}
    assert len(records) == 3
    assert len({record.first_seen_at for record in records}) == 1
    assert all(record.revision == 1 and record.assessment_id == assessment_id for record in records)
    assert {record.original_hostname for record in records} == {
        "API.Example.Test.",
        "api.example.test",
    }
    events = tuple(event for event in reopened.audit_events() if event.kind == "hostname_import")
    assert [event.reason for event in events[:8]] == [
        "accepted",
        "duplicate",
        "outside_scope",
        "outside_scope",
        "outside_parent_domain",
        "outside_parent_domain",
        "invalid_hostname",
        "invalid_hostname",
    ]
    assert all(
        event.assessment_id == str(assessment_id) and event.revision == 1 for event in events
    )
    assert "attacker.test" not in str(events) and "secret" not in str(events)


def test_import_limit_counts_only_new_hostnames(assessment: tuple[ScopeReview, Path, UUID]) -> None:
    review, _, assessment_id = assessment
    assert review.import_hostnames(
        assessment_id,
        "example.test",
        ("first.example.test", "second.example.test", "FIRST.example.test"),
        source="inventory",
        max_accepted=1,
    ) == HostnameImportSummary(3, 1, 1, 1)
    assert review.audit_events()[-2].reason == "limit_reached"
    assert {row.hostname for row in review.hostname_observations(assessment_id)} == {
        "first.example.test"
    }


def test_import_requires_the_pinned_revision_and_an_active_approval(tmp_path: Path) -> None:
    now = datetime(2026, 12, 7, tzinfo=UTC)
    clock = Mock(return_value=now)
    review = ScopeReview(tmp_path / "assessment.sqlite3", clock=clock)
    operator = uuid4()
    first = ScopeRules(domains=(DomainRule(name="example.test"),))
    expiry = now + timedelta(days=1)
    scope = review.approve(operator, first, acknowledged=True, expires_at=expiry)
    original = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    second = ScopeRules(domains=(DomainRule(name="example.test", include_subdomains=True),))
    review.revise(
        scope.scope_id,
        operator,
        second,
        previous_revision=1,
        acknowledged=True,
        expires_at=expiry,
        reason=RevisionReason.SCOPE_CHANGED,
    )
    revised = review.open_assessment(scope.scope_id, operator, revision=2, acknowledged=True)
    rows = ("api.example.test",)
    assert review.import_hostnames(
        original, "example.test", rows, source="file"
    ) == HostnameImportSummary(1, 0, 1, 0)
    assert review.import_hostnames(
        revised, "example.test", rows, source="file"
    ) == HostnameImportSummary(1, 1, 0, 0)
    assert review.hostname_observations(original) == ()
    decisions = [event for event in review.audit_events() if event.kind == "hostname_import"]
    assert [
        (event.assessment_id, event.revision, event.allowed, event.reason) for event in decisions
    ] == [
        (str(original), 1, False, "outside_scope"),
        (str(revised), 2, True, "accepted"),
    ]
    with pytest.raises(AuthorizationError, match="Unknown scope"):
        review.import_hostnames(uuid4(), "example.test", rows, source="file")
    with pytest.raises(ScopeViolationError, match="base domain"):
        review.import_hostnames(revised, "other.test", rows, source="file")
    clock.return_value = expiry
    with pytest.raises(AuthorizationError, match="active"):
        review.import_hostnames(revised, "example.test", rows, source="file")
    before = review.audit_events()
    clock.side_effect = [expiry - timedelta(seconds=1), expiry]
    with pytest.raises(AuthorizationError, match="expired during import"):
        review.import_hostnames(revised, "example.test", ("late.example.test",), source="file")
    assert {record.hostname for record in review.hostname_observations(revised)} == {
        "api.example.test"
    }
    assert review.audit_events() == before
    assert review.hostname_observations(revised)[0].revision == 2


def test_import_rolls_back_findings_and_audit_on_write_error(
    assessment: tuple[ScopeReview, Path, UUID],
) -> None:
    review, database, assessment_id = assessment
    with sqlite3.connect(database) as connection:
        connection.execute(
            """CREATE TRIGGER reject_hostname_audit BEFORE INSERT ON audit_events
            WHEN NEW.reason = 'invalid_hostname' BEGIN SELECT RAISE(ABORT, 'test'); END"""
        )
    before = review.audit_events()
    with pytest.raises(StorageError):
        review.import_hostnames(
            assessment_id, "example.test", ("valid.example.test", "malformed value"), source="file"
        )
    assert review.hostname_observations(assessment_id) == ()
    assert review.audit_events() == before


def test_file_reader_validates_utf8_and_limits(tmp_path: Path) -> None:
    source = tmp_path / "hostnames.txt"
    source.write_bytes(b"\xef\xbb\xbfapi.example.test\r\n\r\nfiles.example.test\n")
    assert read_hostname_file(source) == ("api.example.test", "files.example.test")
    source.write_bytes(b"\xff")
    with pytest.raises(ConfigurationError, match="UTF-8"):
        read_hostname_file(source)
    source.write_bytes(b"x" * (MAX_INPUT_BYTES + 1))
    with pytest.raises(ConfigurationError, match="1 MiB"):
        read_hostname_file(source)
    source.write_bytes(b"api.example.test\n" * 10_001)
    with pytest.raises(ConfigurationError, match="10000 records"):
        read_hostname_file(source)


def test_cli_dry_run_is_read_only_and_import_is_offline(
    assessment: tuple[ScopeReview, Path, UUID], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    review, database, assessment_id = assessment
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AUTORECON_HOSTNAME_MAX_ACCEPTED", "invalid")
    launch = Mock(side_effect=AssertionError("collecting hostname evidence is not allowed"))
    monkeypatch.setattr("subprocess.run", launch)
    monkeypatch.setattr("socket.getaddrinfo", launch)
    monkeypatch.setattr("socket.create_connection", launch)
    monkeypatch.setattr("httpx.Client.send", launch)
    source = tmp_path / "hostnames.txt"
    source.write_text(
        "api.example.test\nAPI.example.test.\nfiles.example.test\nexternal.test\n", encoding="utf-8"
    )
    args = [
        "subdomains",
        "--target",
        "example.test",
        "--scope-db",
        str(database),
        "--assessment-id",
        str(assessment_id),
        "--input",
        str(source),
        "--max-accepted",
        "1",
    ]
    runner = CliRunner()
    missing_ack = runner.invoke(app, [*args, "--dry-run"])
    assert missing_ack.exit_code == 2
    assert "--authorized" in missing_ack.output
    before = database.read_bytes()
    dry_run = runner.invoke(app, [*args, "--authorized", "--dry-run"])
    assert dry_run.exit_code == 0, dry_run.output
    assert "Dry run passed" in dry_run.output
    assert database.read_bytes() == before
    result = runner.invoke(app, [*args, "--authorized", "--source", "inventory"])
    assert result.exit_code == 0, result.output
    assert "Local hostname import" in result.output
    assert re.search(r"\|\s+4\s+\|\s+1\s+\|\s+2\s+\|\s+1\s+\|", result.output.replace("│", "|"))
    assert {record.hostname for record in review.hostname_observations(assessment_id)} == {
        "api.example.test"
    }
    launch.assert_not_called()
