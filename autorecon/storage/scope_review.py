"""Persist scope approvals and audit decisions on supplied evidence."""

import sqlite3
from collections.abc import Callable, Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from uuid import UUID, uuid4

from autorecon.core.exceptions import AuthorizationError, StorageError
from autorecon.core.scope import Decision, ScopePolicy, ScopeRules
from autorecon.utils.file_manager import resolve_local_path

DEFAULT_RETENTION_DAYS = 90

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scope_revisions (
    scope_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    previous_revision INTEGER,
    operator_id TEXT NOT NULL,
    approved_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    acknowledged INTEGER NOT NULL CHECK (acknowledged = 1),
    reason TEXT NOT NULL,
    rules TEXT NOT NULL,
    PRIMARY KEY (scope_id, revision),
    FOREIGN KEY (scope_id, previous_revision) REFERENCES scope_revisions (scope_id, revision)
);
CREATE TABLE IF NOT EXISTS scope_assessments (
    assessment_id TEXT PRIMARY KEY,
    scope_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    FOREIGN KEY (scope_id, revision) REFERENCES scope_revisions (scope_id, revision)
);
CREATE TABLE IF NOT EXISTS audit_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    scope_id TEXT,
    revision INTEGER,
    assessment_id TEXT,
    allowed INTEGER CHECK (allowed IN (0, 1)),
    reason TEXT NOT NULL,
    removed_count INTEGER,
    FOREIGN KEY (scope_id, revision) REFERENCES scope_revisions (scope_id, revision),
    FOREIGN KEY (assessment_id) REFERENCES scope_assessments (assessment_id)
);
CREATE INDEX IF NOT EXISTS audit_events_occurred_at ON audit_events (occurred_at);
"""


class RevisionReason(StrEnum):
    """Recorded reasons for an operator-approved revision."""

    SCOPE_CHANGED = "scope_changed"
    AUTHORIZATION_RENEWED = "authorization_renewed"
    CORRECTION = "correction"


@dataclass(frozen=True)
class ScopeRevision:
    scope_id: UUID
    revision: int
    previous_revision: int | None
    operator_id: UUID
    approved_at: datetime
    expires_at: datetime
    acknowledged: bool
    reason: str
    rules: ScopeRules


@dataclass(frozen=True)
class AuditEvent:
    event_id: int
    occurred_at: str
    kind: str
    scope_id: str | None
    revision: int | None
    assessment_id: str | None
    allowed: bool | None
    reason: str
    removed_count: int | None


def _utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone.")
    return value.astimezone(UTC)


def _timestamp(value: datetime) -> str:
    return value.isoformat(timespec="microseconds")


class ScopeReview:
    """Store versioned approval and review offline evidence for an assessment."""

    def __init__(
        self,
        path: Path,
        *,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if type(retention_days) is not int or retention_days <= 0:
            raise ValueError("Audit retention must be a positive integer number of days.")
        self._path = resolve_local_path(path)
        self._retention = timedelta(days=retention_days)
        self._clock = clock
        with self._connection() as connection:
            connection.executescript(_SCHEMA)

    def approve(
        self, operator_id: UUID, rules: ScopeRules, *, acknowledged: bool, expires_at: datetime
    ) -> ScopeRevision:
        """Record an operator's initial scope approval."""
        if not isinstance(operator_id, UUID) or acknowledged is not True:
            raise AuthorizationError("Explicit authorization acknowledgement is required.")
        with self._connection(write=True) as connection:
            now = _utc(self._clock())
            expiry = _utc(expires_at)
            if expiry <= now:
                raise AuthorizationError("Scope approval must expire after it is approved.")
            revision = ScopeRevision(
                uuid4(), 1, None, operator_id, now, expiry, True, "initial_approval", rules
            )
            self._write_revision(connection, revision)
            self._event(connection, now, "authorization", revision.reason, revision, allowed=True)
        return revision

    def revise(
        self,
        scope_id: UUID,
        operator_id: UUID,
        rules: ScopeRules,
        *,
        previous_revision: int,
        acknowledged: bool,
        expires_at: datetime,
        reason: RevisionReason,
    ) -> ScopeRevision:
        """Create an approved revision without changing existing assessment bindings."""
        if not isinstance(reason, RevisionReason):
            raise AuthorizationError("A scope revision requires a recognized reason.")
        with self._connection(write=True) as connection:
            prior = self._latest(connection, scope_id)
            if prior.operator_id != operator_id or acknowledged is not True:
                raise AuthorizationError("The recorded operator must acknowledge the revision.")
            if prior.revision != previous_revision:
                raise AuthorizationError("Revalidate the latest scope revision before approving.")
            now = _utc(self._clock())
            expiry = _utc(expires_at)
            if now < prior.approved_at or expiry <= now:
                raise AuthorizationError("Scope revision timestamps are invalid.")
            revision = ScopeRevision(
                scope_id,
                prior.revision + 1,
                prior.revision,
                operator_id,
                now,
                expiry,
                True,
                reason.value,
                rules,
            )
            self._write_revision(connection, revision)
            self._event(connection, now, "scope_revision", revision.reason, revision, allowed=True)
        return revision

    def open_assessment(
        self, scope_id: UUID, operator_id: UUID, *, revision: int, acknowledged: bool
    ) -> UUID:
        """Pin a local evidence assessment to the currently approved revision."""
        with self._connection(write=True) as connection:
            current = self._latest(connection, scope_id)
            now = _utc(self._clock())
            if operator_id != current.operator_id or acknowledged is not True:
                reason = "operator_acknowledgement_required"
            elif current.revision != revision:
                reason = "scope_revision_changed"
            elif not current.approved_at <= now < current.expires_at:
                reason = "expired_approval"
            else:
                assessment_id = uuid4()
                connection.execute(
                    "INSERT INTO scope_assessments VALUES (?, ?, ?)",
                    (str(assessment_id), str(scope_id), current.revision),
                )
                self._event(
                    connection,
                    now,
                    "authorization",
                    "assessment_acknowledged",
                    current,
                    assessment_id=assessment_id,
                    allowed=True,
                )
                return assessment_id
            self._event(connection, now, "authorization", reason, current, allowed=False)
        raise AuthorizationError(
            "A current scope revision and operator acknowledgement are required."
        )

    def review_target(self, assessment_id: UUID, target: str) -> Decision:
        return self._review(assessment_id, "target", lambda policy: policy.target(target))

    def review_dns(self, assessment_id: UUID, host: str, answers: Sequence[str]) -> Decision:
        return self._review(assessment_id, "dns", lambda policy: policy.dns(host, answers))

    def review_peer(
        self, assessment_id: UUID, host: str, answers: Sequence[str], observed_ip: str
    ) -> Decision:
        return self._review(
            assessment_id, "peer", lambda policy: policy.peer(host, answers, observed_ip)
        )

    def review_redirect(
        self, assessment_id: UUID, source: str, location: str, answers: Sequence[str]
    ) -> Decision:
        return self._review(
            assessment_id, "redirect", lambda policy: policy.redirect(source, location, answers)
        )

    def audit_events(self) -> tuple[AuditEvent, ...]:
        """Return metadata-only events in append order."""
        with self._connection() as connection:
            rows = connection.execute("SELECT * FROM audit_events ORDER BY event_id")
            return tuple(
                AuditEvent(
                    row["event_id"],
                    row["occurred_at"],
                    row["kind"],
                    row["scope_id"],
                    row["revision"],
                    row["assessment_id"],
                    None if row["allowed"] is None else bool(row["allowed"]),
                    row["reason"],
                    row["removed_count"],
                )
                for row in rows
            )

    def cleanup_audit(self) -> int:
        """Explicitly remove expired events and record the count atomically."""
        with self._connection(write=True) as connection:
            now = _utc(self._clock())
            removed = connection.execute(
                "DELETE FROM audit_events WHERE occurred_at < ?",
                (_timestamp(now - self._retention),),
            ).rowcount
            self._event(connection, now, "cleanup", "retention_cleanup", removed_count=removed)
            return removed

    @contextmanager
    def _connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            with closing(sqlite3.connect(self._path)) as connection, connection:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys = ON")
                if write:
                    connection.execute("BEGIN IMMEDIATE")
                yield connection
        except sqlite3.Error as exc:
            raise StorageError("The scope review database could not be updated or read.") from exc

    def _review(
        self, assessment_id: UUID, kind: str, evaluate: Callable[[ScopePolicy], Decision]
    ) -> Decision:
        with self._connection(write=True) as connection:
            row = connection.execute(
                """SELECT r.* FROM scope_revisions r JOIN scope_assessments a
                ON a.scope_id = r.scope_id AND a.revision = r.revision
                WHERE a.assessment_id = ?""",
                (str(assessment_id),),
            ).fetchone()
            if row is None:
                raise AuthorizationError("Unknown scope assessment.")
            revision = self._revision(row)
            now = _utc(self._clock())
            decision = (
                evaluate(ScopePolicy(revision.rules))
                if revision.approved_at <= now < revision.expires_at
                else Decision("expired_approval")
            )
            self._event(
                connection,
                now,
                kind,
                decision.reason,
                revision,
                assessment_id=assessment_id,
                allowed=decision.allowed,
            )
            return decision

    @staticmethod
    def _latest(connection: sqlite3.Connection, scope_id: UUID) -> ScopeRevision:
        row = connection.execute(
            "SELECT * FROM scope_revisions WHERE scope_id = ? ORDER BY revision DESC LIMIT 1",
            (str(scope_id),),
        ).fetchone()
        if row is None:
            raise AuthorizationError("Unknown approved scope.")
        return ScopeReview._revision(row)

    @staticmethod
    def _revision(row: sqlite3.Row) -> ScopeRevision:
        return ScopeRevision(
            UUID(row["scope_id"]),
            row["revision"],
            row["previous_revision"],
            UUID(row["operator_id"]),
            datetime.fromisoformat(row["approved_at"]),
            datetime.fromisoformat(row["expires_at"]),
            bool(row["acknowledged"]),
            row["reason"],
            ScopeRules.model_validate_json(row["rules"]),
        )

    @staticmethod
    def _write_revision(connection: sqlite3.Connection, revision: ScopeRevision) -> None:
        connection.execute(
            "INSERT INTO scope_revisions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(revision.scope_id),
                revision.revision,
                revision.previous_revision,
                str(revision.operator_id),
                _timestamp(revision.approved_at),
                _timestamp(revision.expires_at),
                int(revision.acknowledged),
                revision.reason,
                revision.rules.model_dump_json(),
            ),
        )

    @staticmethod
    def _event(
        connection: sqlite3.Connection,
        now: datetime,
        kind: str,
        reason: str,
        scope: ScopeRevision | None = None,
        *,
        assessment_id: UUID | None = None,
        allowed: bool | None = None,
        removed_count: int | None = None,
    ) -> None:
        connection.execute(
            """INSERT INTO audit_events
            (occurred_at, kind, scope_id, revision, assessment_id, allowed, reason, removed_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                _timestamp(now),
                kind,
                str(scope.scope_id) if scope else None,
                scope.revision if scope else None,
                str(assessment_id) if assessment_id else None,
                allowed,
                reason,
                removed_count,
            ),
        )
