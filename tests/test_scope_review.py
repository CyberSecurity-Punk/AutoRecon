import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from autorecon.core.exceptions import AuthorizationError, StorageError
from autorecon.core.scope import DNSFailure, DomainRule, ScopePolicy, ScopeRules
from autorecon.storage.scope_review import RevisionReason, ScopeReview

NOW = datetime(2026, 12, 7, 10, tzinfo=UTC)
EXPIRY = NOW + timedelta(days=180)


@pytest.fixture
def rules() -> ScopeRules:
    return ScopeRules(
        domains=(DomainRule(name="Example.COM.", include_subdomains=True),),
        excluded_domains=(DomainRule(name="excluded.example.com", include_subdomains=True),),
        networks=("192.0.2.0/24", "2001:db8::/48"),
        excluded_networks=("192.0.2.128/25",),
        web_origins=("https://example.com", "https://api.example.com", "https://192.0.2.10"),
    )


def test_scope_rules_reject_invalid_approval_boundaries() -> None:
    with pytest.raises(ValidationError, match="at least one"):
        ScopeRules()
    with pytest.raises(ValidationError):
        ScopeRules(networks=("192.0.2.4/24",))
    with pytest.raises(ValidationError):
        ScopeRules(networks=("::ffff:192.0.2.5/128",))
    with pytest.raises(ValidationError, match="must be origins"):
        ScopeRules(networks=("192.0.2.1",), web_origins=("https://192.0.2.1/private",))


@pytest.mark.parametrize(
    ("target", "reason"),
    [
        ("API.Example.Com.", "allowed"),
        ("excluded.example.com", "outside_scope"),
        ("one.excluded.example.com", "outside_scope"),
        ("example.com.invalid", "outside_scope"),
        ("badexample.com", "outside_scope"),
        ("192.0.2.0/25", "allowed"),
        ("192.0.2.0/24", "outside_scope"),
        ("192.0.2.127", "allowed"),
        ("192.0.2.128", "outside_scope"),
        ("192.0.2.9/24", "invalid_target"),
        ("2001:db8:0:ffff::1", "allowed"),
        ("2001:db8:1::1", "outside_scope"),
        ("fe80::1%eth0", "invalid_target"),
        ("::ffff:192.0.2.1", "invalid_target"),
        ("https://example.com:443/path", "allowed"),
        ("https://example.com:8443/path", "unapproved_origin"),
        ("https://[2001:db8::1]junk/path", "invalid_target"),
    ],
)
def test_target_boundaries(rules: ScopeRules, target: str, reason: str) -> None:
    assert ScopePolicy(rules).target(target).reason == reason


def test_domain_inclusion_requires_subdomain_opt_in() -> None:
    policy = ScopePolicy(ScopeRules(domains=(DomainRule(name="example.com"),)))
    assert policy.target("example.com").allowed
    assert policy.target("sub.example.com").reason == "outside_scope"
    assert policy.dns("example.com", ("192.0.2.10",)).reason == "unapproved_address"


def test_operator_approval_and_revision_are_pinned_after_reopen(
    tmp_path: Path, rules: ScopeRules
) -> None:
    path = tmp_path / "audit.sqlite3"
    store = ScopeReview(path, clock=lambda: NOW)
    operator = uuid4()
    with pytest.raises(AuthorizationError, match="acknowledgement"):
        store.approve(operator, rules, acknowledged=False, expires_at=EXPIRY)
    scope = store.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    with pytest.raises(AuthorizationError, match="acknowledgement"):
        store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=False)
    original = store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    replacement = ScopeRules(networks=("198.51.100.0/24",))
    options = {
        "previous_revision": 1,
        "acknowledged": True,
        "expires_at": EXPIRY,
        "reason": RevisionReason.SCOPE_CHANGED,
    }
    with pytest.raises(AuthorizationError, match="recorded operator"):
        store.revise(scope.scope_id, uuid4(), replacement, **options)
    with pytest.raises(AuthorizationError, match="acknowledge"):
        store.revise(scope.scope_id, operator, replacement, **{**options, "acknowledged": False})
    revised = store.revise(scope.scope_id, operator, replacement, **options)
    assert (revised.revision, revised.previous_revision, revised.reason) == (2, 1, "scope_changed")
    assert revised.approved_at == NOW and revised.acknowledged is True
    with pytest.raises(AuthorizationError, match="latest scope revision"):
        store.revise(scope.scope_id, operator, replacement, **options)
    with pytest.raises(AuthorizationError, match="current scope revision"):
        store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)

    store = ScopeReview(path, clock=lambda: NOW)
    later = store.open_assessment(scope.scope_id, operator, revision=2, acknowledged=True)
    assert store.review_target(original, "192.0.2.1").allowed
    assert not store.review_target(later, "192.0.2.1").allowed
    assert store.review_target(later, "198.51.100.1").allowed
    audit = store.audit_events()
    assert any(event.kind == "scope_revision" and event.revision == 2 for event in audit)
    assert any(
        event.kind == "authorization" and event.reason == "scope_revision_changed"
        for event in audit
    )
    assert [event.revision for event in audit if event.kind == "target"] == [1, 2, 2]


def test_expiry_denies_bound_assessment(tmp_path: Path, rules: ScopeRules) -> None:
    clock = Mock(return_value=NOW)
    store = ScopeReview(tmp_path / "audit.sqlite3", clock=clock)
    operator = uuid4()
    scope = store.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    clock.return_value = EXPIRY
    assert store.review_target(assessment, "example.com").reason == "expired_approval"
    assert store.audit_events()[-1].allowed is False


def test_dns_and_peer_evidence_are_checked_and_audited(
    tmp_path: Path, rules: ScopeRules, monkeypatch: pytest.MonkeyPatch
) -> None:
    network = Mock(side_effect=AssertionError("offline evidence review attempted network access"))
    monkeypatch.setattr("socket.getaddrinfo", network)
    monkeypatch.setattr("socket.create_connection", network)
    resolve_fixture = Mock(return_value=("192.0.2.10", "2001:db8::5"))
    store = ScopeReview(tmp_path / "audit.sqlite3", clock=lambda: NOW)
    operator = uuid4()
    scope = store.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    answers = resolve_fixture("example.com")
    assert store.review_dns(assessment, "example.com", answers).allowed
    assert store.review_dns(assessment, "example.com", ()).reason == "missing_answers"
    for unapproved in ("192.0.2.130", "2001:db8:1::1"):
        assert (
            store.review_dns(assessment, "example.com", (*answers, unapproved)).reason
            == "unapproved_address"
        )
    assert (
        store.review_dns(assessment, "example.com", (*answers, "::ffff:192.0.2.9")).reason
        == "invalid_answer"
    )
    assert store.review_peer(assessment, "example.com", answers, "2001:db8::5").allowed
    assert (
        store.review_peer(assessment, "example.com", answers, "192.0.2.11").reason
        == "peer_mismatch"
    )
    assert (
        store.review_peer(assessment, "example.com", answers, "127.0.0.1").reason == "peer_mismatch"
    )
    assert store.review_peer(assessment, "192.0.2.10", (), "192.0.2.10").allowed
    assert (
        store.review_peer(assessment, "192.0.2.0/25", answers, "192.0.2.10").reason
        == "invalid_target"
    )
    network.assert_not_called()
    audit = store.audit_events()
    assert [event.allowed for event in audit if event.kind == "dns"] == [
        True,
        False,
        False,
        False,
        False,
    ]
    assert [event.allowed for event in audit if event.kind == "peer"] == [
        True,
        False,
        False,
        True,
        False,
    ]


@pytest.mark.parametrize("failure", ["dns_failed", "dns_timeout"])
def test_reported_dns_failure_is_distinct_from_empty_answers(
    tmp_path: Path, rules: ScopeRules, failure: DNSFailure
) -> None:
    review = ScopeReview(tmp_path / "audit.sqlite3", clock=lambda: NOW)
    operator = uuid4()
    scope = review.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)

    assert review.review_dns(assessment, "example.com", ()).reason == "missing_answers"
    assert review.review_dns(assessment, "example.com", (), failure=failure).reason == failure
    event = review.audit_events()[-1]
    assert (event.kind, event.allowed, event.reason) == ("dns", False, failure)
    assert event.assessment_id == str(assessment) and event.revision == 1


def test_dns_failure_rejects_conflicting_answers_and_untrusted_status(
    tmp_path: Path, rules: ScopeRules
) -> None:
    review = ScopeReview(tmp_path / "audit.sqlite3", clock=lambda: NOW)
    operator = uuid4()
    scope = review.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)

    assert (
        review.review_dns(assessment, "example.com", ("192.0.2.10",), failure="dns_timeout").reason
        == "invalid_answer"
    )
    untrusted = cast(DNSFailure, "resolver diagnostic with token=redaction-example")
    assert (
        review.review_dns(assessment, "example.com", (), failure=untrusted).reason
        == "invalid_answer"
    )
    assert "redaction-example" not in str(review.audit_events())


@pytest.mark.parametrize(
    ("expected", "observed", "reason"),
    [
        ("192.0.2.10", "192.0.2.10", "allowed"),
        ("2001:db8::5", "2001:db8:0:0:0:0:0:5", "allowed"),
        ("192.0.2.10", "2001:db8::5", "peer_mismatch"),
        ("192.0.2.10", "192.0.2.11", "peer_mismatch"),
        ("192.0.2.10", None, "unverifiable_peer"),
        ("192.0.2.10", "::ffff:192.0.2.10", "unverifiable_peer"),
        ("192.0.2.10", "redaction-example", "unverifiable_peer"),
        ("192.0.2.11", "192.0.2.11", "unapproved_destination"),
        ("0xc000020a", "192.0.2.10", "invalid_destination"),
    ],
)
def test_offline_peer_review_can_require_the_selected_address(
    tmp_path: Path, rules: ScopeRules, expected: str, observed: str | None, reason: str
) -> None:
    review = ScopeReview(tmp_path / "audit.sqlite3", clock=lambda: NOW)
    operator = uuid4()
    scope = review.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)

    decision = review.review_peer(
        assessment, "example.com", ("192.0.2.10", "2001:db8::5"), observed, expected_ip=expected
    )
    assert decision.reason == reason
    event = review.audit_events()[-1]
    assert (event.kind, event.allowed, event.reason) == ("peer", reason == "allowed", reason)
    assert "192.0.2." not in str(event) and "redaction-example" not in str(event)


def test_peer_decision_is_not_returned_if_audit_write_fails(
    tmp_path: Path, rules: ScopeRules
) -> None:
    path = tmp_path / "audit.sqlite3"
    review = ScopeReview(path, clock=lambda: NOW)
    operator = uuid4()
    scope = review.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = review.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TRIGGER forbid_peer_event BEFORE INSERT ON audit_events
            WHEN NEW.kind = 'peer' BEGIN SELECT RAISE(ABORT, 'test'); END"""
        )

    with pytest.raises(StorageError):
        review.review_peer(
            assessment, "example.com", ("192.0.2.10",), "192.0.2.10", expected_ip="192.0.2.10"
        )
    assert [event.kind for event in review.audit_events()] == ["authorization", "authorization"]


@pytest.mark.parametrize(
    ("location", "answer", "reason"),
    [
        ("/next?token=redaction-example", "192.0.2.10", "allowed"),
        ("https://example.com:443/next", "192.0.2.10", "allowed"),
        ("https://api.example.com/next", "192.0.2.10", "cross_origin_redirect"),
        ("//localhost/next", "192.0.2.10", "cross_origin_redirect"),
        ("https://example.com:8443", "192.0.2.10", "cross_origin_redirect"),
        ("http://example.com/", "192.0.2.10", "cross_origin_redirect"),
        ("file:///etc/hosts", "192.0.2.10", "invalid_redirect"),
        ("https://user:redaction-example@example.com", "192.0.2.10", "invalid_redirect"),
        ("///localhost/next", "192.0.2.10", "invalid_redirect"),
        ("https://example.com./next", "192.0.2.10", "invalid_redirect"),
        ("https://0x7f000001/next", "192.0.2.10", "invalid_redirect"),
        ("/next", "192.0.2.128", "unapproved_address"),
    ],
)
def test_redirect_decisions_redact_raw_inputs(
    tmp_path: Path, rules: ScopeRules, location: str, answer: str, reason: str
) -> None:
    store = ScopeReview(tmp_path / "audit.sqlite3", clock=lambda: NOW)
    operator = uuid4()
    scope = store.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    decision = store.review_redirect(
        assessment, "https://example.com/a?token=redaction-example", location, (answer,)
    )
    assert decision.reason == reason
    event = store.audit_events()[-1]
    assert (event.kind, event.allowed, event.reason) == ("redirect", decision.allowed, reason)
    event_data = str(asdict(event))
    assert "redaction-example" not in event_data and "example.com" not in event_data


def test_retention_is_explicit_configurable_and_keeps_scope_history(
    tmp_path: Path, rules: ScopeRules
) -> None:
    clock = Mock(return_value=NOW)
    path = tmp_path / "audit.sqlite3"
    store = ScopeReview(path, clock=clock)
    operator = uuid4()
    scope = store.approve(operator, rules, acknowledged=True, expires_at=EXPIRY)
    assessment = store.open_assessment(scope.scope_id, operator, revision=1, acknowledged=True)
    clock.return_value = NOW + timedelta(days=90)
    assert store.cleanup_audit() == 0
    clock.return_value += timedelta(seconds=1)
    assert len(store.audit_events()) == 3
    assert store.cleanup_audit() == 2
    assert store.audit_events()[-1].removed_count == 2
    assert store.review_target(assessment, "example.com").allowed
    custom = ScopeReview(path, retention_days=2, clock=clock)
    clock.return_value += timedelta(days=3)
    assert custom.cleanup_audit() == 3
    assert custom.audit_events()[0].kind == "cleanup"
    assert custom.review_target(assessment, "example.com").allowed


def test_cleanup_rolls_back_if_it_cannot_record_audit(tmp_path: Path, rules: ScopeRules) -> None:
    clock = Mock(return_value=NOW)
    path = tmp_path / "audit.sqlite3"
    store = ScopeReview(path, retention_days=1, clock=clock)
    store.approve(uuid4(), rules, acknowledged=True, expires_at=EXPIRY)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TRIGGER forbid_cleanup BEFORE INSERT ON audit_events
            WHEN NEW.kind = 'cleanup' BEGIN SELECT RAISE(ABORT, 'test'); END"""
        )
    clock.return_value += timedelta(days=2)
    with pytest.raises(StorageError):
        store.cleanup_audit()
    assert [event.kind for event in store.audit_events()] == ["authorization"]
