import json
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from typer.testing import CliRunner

from autorecon.cli import app
from autorecon.core.exceptions import AuthorizationError, StorageError
from autorecon.core.scope import DomainRule, ScopeRules
from autorecon.models.http_observations import HTTPImportSummary
from autorecon.storage.scope_review import RevisionReason, ScopeReview

HOST = "app.example.test"


def evidence(at: datetime, **changes: object) -> str:
    record = {
        "hostname": HOST,
        "scheme": "https",
        "outcome": "reachable",
        "http_status": 503,
        "observed_at": at.isoformat(),
        "dns_answers": ["192.0.2.10", "2001:db8::10"],
        "expected_ip": "192.0.2.10",
        "observed_peer": "192.0.2.10",
    }
    return json.dumps(record | changes)


@pytest.fixture
def assessment(tmp_path: Path) -> tuple[ScopeReview, Path, UUID, datetime]:
    path = tmp_path / "assessment.sqlite3"
    now = datetime.now(UTC)
    clock = Mock(return_value=now - timedelta(minutes=5))
    review = ScopeReview(path, clock=clock)
    owner = uuid4()
    rules = ScopeRules(
        domains=(DomainRule(name="example.test", include_subdomains=True),),
        excluded_domains=(DomainRule(name="blocked.example.test"),),
        networks=("192.0.2.0/24", "2001:db8::/32"),
        web_origins=(f"http://{HOST}", f"https://{HOST}", "https://other.example.test"),
    )
    scope = review.approve(owner, rules, acknowledged=True, expires_at=now + timedelta(days=1))
    assessment_id = review.open_assessment(scope.scope_id, owner, revision=1, acknowledged=True)
    clock.return_value = now
    review.import_hostnames(
        assessment_id,
        "example.test",
        (HOST, "blocked.example.test", "no-origin.example.test"),
        source="inventory",
    )
    return review, path, assessment_id, now - timedelta(seconds=2)


def test_import_preserves_scope_provenance_and_reported_outcomes(
    assessment: tuple[ScopeReview, Path, UUID, datetime],
) -> None:
    review, path, assessment_id, observed_at = assessment
    records = (
        evidence(
            observed_at,
            final_url=f"https://{HOST}/private?token=redacted-example",
            metadata={"title": "[untrusted markup]", "tls_valid": True, "response_time_ms": 21},
        ),
        evidence(observed_at, scheme="http", http_status=401),
        evidence(
            observed_at,
            outcome="unreachable",
            http_status=None,
            error_category="connection_refused",
            dns_answers=[],
            expected_ip=None,
            observed_peer=None,
        ),
        evidence(
            observed_at,
            outcome="failed",
            http_status=None,
            error_category="tls_expired",
            dns_answers=[],
            expected_ip=None,
            observed_peer=None,
            metadata={"tls_valid": False},
        ),
        evidence(
            observed_at,
            outcome="failed",
            http_status=None,
            error_category="timeout",
            dns_answers=[],
            expected_ip=None,
            observed_peer=None,
        ),
    )
    assert review.import_http_observations(
        assessment_id, "example.test", records, source="inventory"
    ) == HTTPImportSummary(5, 2, 1, 0, 2)
    reopened = ScopeReview(path, read_only=True)
    saved = reopened.http_observations(assessment_id)
    assert [(item.port, item.outcome, item.http_status) for item in saved] == [
        (443, "reachable", 503),
        (80, "reachable", 401),
        (443, "unreachable", None),
        (443, "failed", None),
        (443, "failed", None),
    ]
    assert all(item.revision == 1 and item.source == "inventory" for item in saved)
    assert saved[0].observed_at == observed_at
    assert saved[0].metadata.title == "[untrusted markup]"
    assert saved[0].final_origin == f"https://{HOST}:443"
    assert "redacted-example" not in str(saved)
    assert "192.0.2.10" not in str(saved)
    assert [item.reason for item in reopened.audit_events() if item.kind == "http_import"] == [
        "reachable",
        "reachable",
        "connection_refused",
        "tls_expired",
        "timeout",
    ]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"hostname": "blocked.example.test"}, "outside_scope"),
        ({"hostname": "not-imported.example.test"}, "hostname_not_in_assessment"),
        ({"hostname": "no-origin.example.test"}, "unapproved_origin"),
        ({"dns_answers": ["192.0.2.10", "203.0.113.1"]}, "unapproved_address"),
        ({"dns_answers": []}, "missing_answers"),
        ({"observed_peer": "2001:db8::10"}, "peer_mismatch"),
        ({"observed_peer": None}, "unverifiable_peer"),
        ({"final_url": "https://other.example.test/path"}, "cross_origin_redirect"),
        ({"final_url": "file:///example"}, "invalid_redirect"),
        ({"final_url": "/relative"}, "invalid_redirect"),
        ({"port": 8080}, "invalid_http_observation"),
        ({"metadata": {"title": "unsafe\nheader"}}, "invalid_http_observation"),
        ({"metadata": {"tls_valid": False}}, "invalid_http_observation"),
        ({"observed_at": "2000-01-01T00:00:00Z"}, "observation_outside_approval"),
    ],
)
def test_invalid_or_out_of_scope_observations_never_reach_storage(
    assessment: tuple[ScopeReview, Path, UUID, datetime], changes: dict[str, object], reason: str
) -> None:
    review, _, assessment_id, observed_at = assessment
    assert review.import_http_observations(
        assessment_id, "example.test", (evidence(observed_at, **changes),), source="fixture"
    ) == HTTPImportSummary(1, 0, 0, 1, 0)
    assert review.http_observations(assessment_id) == ()
    event = review.audit_events()[-1]
    assert (event.kind, event.allowed, event.reason) == ("http_import", False, reason)


def test_new_scope_revision_does_not_expand_original_http_scope(tmp_path: Path) -> None:
    approved = datetime(2026, 12, 7, 10, tzinfo=UTC)
    clock = Mock(return_value=approved)
    review = ScopeReview(tmp_path / "scope.sqlite3", clock=clock)
    owner = uuid4()
    rules = ScopeRules(
        domains=(DomainRule(name="example.test", include_subdomains=True),),
        networks=("192.0.2.0/24", "2001:db8::/32"),
    )
    expires = approved + timedelta(days=1)
    scope = review.approve(owner, rules, acknowledged=True, expires_at=expires)
    old = review.open_assessment(scope.scope_id, owner, revision=1, acknowledged=True)
    review.import_hostnames(old, "example.test", (HOST,), source="file")
    updated_rules = ScopeRules.model_validate(
        rules.model_dump() | {"web_origins": [f"https://{HOST}"]}
    )
    review.revise(
        scope.scope_id,
        owner,
        updated_rules,
        previous_revision=1,
        acknowledged=True,
        expires_at=expires,
        reason=RevisionReason.SCOPE_CHANGED,
    )
    new = review.open_assessment(scope.scope_id, owner, revision=2, acknowledged=True)
    review.import_hostnames(new, "example.test", (HOST,), source="file")
    rows = (evidence(approved),)
    assert review.import_http_observations(old, "example.test", rows, source="file").rejected == 1
    assert review.import_http_observations(new, "example.test", rows, source="file").reachable == 1
    assert review.http_observations(old) == ()
    assert review.http_observations(new)[0].revision == 2
    clock.return_value = expires
    with pytest.raises(AuthorizationError, match="active"):
        review.import_http_observations(new, "example.test", rows, source="file")


def test_audit_failure_rolls_back_http_import(
    assessment: tuple[ScopeReview, Path, UUID, datetime],
) -> None:
    review, path, assessment_id, observed_at = assessment
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TRIGGER fail_http_audit BEFORE INSERT ON audit_events
            WHEN NEW.reason = 'invalid_http_observation' BEGIN SELECT RAISE(ABORT, 'test'); END"""
        )
    before = review.audit_events()
    with pytest.raises(StorageError):
        review.import_http_observations(
            assessment_id, "example.test", (evidence(observed_at), "malformed"), source="file"
        )
    assert review.audit_events() == before
    assert review.http_observations(assessment_id) == ()


def test_hosts_dry_run_imports_no_network_evidence_and_writes_only_on_import(
    assessment: tuple[ScopeReview, Path, UUID, datetime], monkeypatch: pytest.MonkeyPatch
) -> None:
    review, path, assessment_id, observed_at = assessment
    monkeypatch.chdir(path.parent)
    network = Mock(side_effect=AssertionError("network activity during offline evidence import"))
    for name in (
        "socket.getaddrinfo",
        "socket.create_connection",
        "httpx.Client.send",
        "subprocess.run",
    ):
        monkeypatch.setattr(name, network)
    input_path = path.parent / "observations.jsonl"
    input_path.write_text(evidence(observed_at) + "\ninvalid\n", encoding="utf-8")
    args = [
        "hosts",
        "--target",
        "example.test",
        "--scope-db",
        str(path),
        "--assessment-id",
        str(assessment_id),
        "--input",
        str(input_path),
    ]
    runner = CliRunner()
    assert runner.invoke(app, [*args, "--dry-run"]).exit_code == 2
    before = path.read_bytes()
    preview = runner.invoke(app, [*args, "--authorized", "--dry-run"])
    assert preview.exit_code == 0, preview.output
    assert "Dry run passed" in preview.output and path.read_bytes() == before
    result = runner.invoke(app, [*args, "--authorized"])
    assert result.exit_code == 0, result.output
    assert "Supplied HTTP observations" in result.output
    assert len(review.http_observations(assessment_id)) == 1
    assert review.audit_events()[-1].reason == "invalid_http_observation"
    network.assert_not_called()


def test_host_observation_modules_import_without_network_or_processes() -> None:
    script = """
import importlib
import sys

attempts = []

def forbid_side_effect(event, args):
    if event.startswith(('socket.', 'subprocess.')) or event in {
        'os.system', 'os.spawn', 'os.posix_spawn', 'os.exec', 'os.startfile',
    }:
        attempts.append(event)
        raise AssertionError(event)

sys.addaudithook(forbid_side_effect)
importlib.import_module('autorecon.modules.hosts.service')
importlib.import_module('autorecon.commands.hosts')
assert not attempts, attempts
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
