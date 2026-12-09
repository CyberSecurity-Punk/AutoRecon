"""Assessment-scoped SELECT queries and safe projections for the local dashboard."""

import json
import math
import re
import sqlite3
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from typing import cast
from uuid import UUID

from autorecon.core.scope import ScopeRules
from autorecon.dashboard_api.errors import not_found
from autorecon.dashboard_api.schemas import (
    APPROVAL_REASONS,
    AUDIT_KINDS,
    AUDIT_REASONS,
    HTTP_ERRORS,
    AssessmentQuery,
    AssessmentSummary,
    AuditEvent,
    AuditQuery,
    DailyCount,
    HostnameDetail,
    HostnameDetailQuery,
    HostnameProvenance,
    HostnameQuery,
    HostnameSummary,
    HTTPMetadata,
    HTTPObservation,
    ObservationQuery,
    Outcome,
    Overview,
    OverviewTotals,
    Page,
    RevisionSummary,
    ScopeDetails,
    ScopedPage,
    SourceCount,
    StatusFamily,
    TimeRangeQuery,
    hostname_value,
    source_label,
    utc_text,
)

_ASSESSMENTS = """
SELECT a.assessment_id, a.scope_id, a.revision, r.approved_at, r.expires_at,
       CASE WHEN r.approved_at > ? THEN 'not_yet_valid'
            WHEN r.expires_at <= ? THEN 'expired' ELSE 'active' END AS scope_status,
       (SELECT MIN(e.occurred_at) FROM audit_events e
        WHERE e.assessment_id = a.assessment_id AND e.scope_id = a.scope_id
          AND e.revision = a.revision AND e.kind = 'authorization'
          AND e.allowed = 1 AND e.reason = 'assessment_acknowledged') AS assessment_started_at
FROM scope_assessments a JOIN scope_revisions r
ON (a.scope_id, a.revision) = (r.scope_id, r.revision)
"""
_AUDIT_SCOPE = "assessment_id = ? AND scope_id = ? AND revision = ?"
_HOST_FIELDS = """
f.hostname, f.first_seen_at,
(SELECT COUNT(DISTINCT p.source) FROM hostname_observations p
 WHERE (p.assessment_id, p.hostname) = (f.assessment_id, f.hostname)) AS source_count,
(SELECT COUNT(*) FROM hostname_observations p
 WHERE (p.assessment_id, p.hostname) = (f.assessment_id, f.hostname)) AS provenance_count,
(SELECT COUNT(*) FROM http_observations o
 WHERE (o.assessment_id, o.hostname) = (f.assessment_id, f.hostname)) AS http_observation_count,
(SELECT MAX(o.observed_at) FROM http_observations o
 WHERE (o.assessment_id, o.hostname) = (f.assessment_id, f.hostname)) AS latest_http_observed_at
"""
_HTTP_SOURCE = """
SELECT observation_id, assessment_id, hostname, scheme, port, outcome, http_status,
       error_category, final_origin, observed_at, imported_at, source,
       CASE WHEN length(metadata) <= 8192 AND json_valid(metadata)
            THEN metadata ELSE '{}' END AS metadata
FROM http_observations
"""
_HTTP_ROWS = f"""
SELECT h.*,
       CASE WHEN scheme = 'http' THEN 'not_applicable'
            WHEN json_type(metadata, '$.tls_valid') = 'true' THEN 'valid'
            WHEN json_type(metadata, '$.tls_valid') = 'false' THEN 'invalid'
            ELSE 'unknown' END AS tls_status
FROM ({_HTTP_SOURCE}) h
"""
_STATUS_FAMILIES: tuple[StatusFamily, ...] = ("1xx", "2xx", "3xx", "4xx", "5xx")
_STATUS_START = {family: (index + 1) * 100 for index, family in enumerate(_STATUS_FAMILIES)}
_MEDIA_TYPE = re.compile(r"[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+")
_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}
_AUDIT_FIELDS = "event_id, occurred_at, kind, allowed, reason"


def _page[T](
    conn: sqlite3.Connection,
    *,
    fields: str,
    source: str,
    params: list[object],
    order: str,
    page: int,
    size: int,
    project: Callable[[sqlite3.Row], T],
) -> Page[T]:
    """Page a fixed query with bound values and a stable order."""
    total = conn.execute(f"SELECT COUNT(*) {source}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT {fields} {source} ORDER BY {order} LIMIT ? OFFSET ?",
        [*params, size, (page - 1) * size],
    )
    return Page(items=[project(row) for row in rows], page=page, page_size=size, total=total)


def _safe_media_type(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 200:
        return None
    media_type = value.split(";", 1)[0].strip().lower()
    return media_type if _MEDIA_TYPE.fullmatch(media_type) else None


def _reported_time(value: object) -> datetime | None:
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone(UTC) if parsed.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def _response_time(value: object) -> float | None:
    if not isinstance(value, (float, int)) or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _http_row(row: sqlite3.Row) -> HTTPObservation:
    metadata = json.loads(row["metadata"])
    if not isinstance(metadata, dict):
        metadata = {}
    hostname = hostname_value(row["hostname"])
    tls = row["tls_status"]
    origin = f"{row['scheme']}://{hostname}:{row['port']}"
    return HTTPObservation(
        observation_id=row["observation_id"],
        hostname=hostname,
        scheme=row["scheme"],
        port=row["port"],
        outcome=row["outcome"],
        http_status=row["http_status"],
        error_category=row["error_category"] if row["error_category"] in HTTP_ERRORS else None,
        final_origin=origin if row["final_origin"] == origin else None,
        observed_at=row["observed_at"],
        imported_at=row["imported_at"],
        source=source_label(row["source"]),
        tls_status=tls,
        metadata=HTTPMetadata(
            content_type=_safe_media_type(metadata.get("content_type")),
            tls_valid={"valid": True, "invalid": False}.get(tls),
            tls_expires_at=(
                _reported_time(metadata.get("tls_expires_at")) if row["scheme"] == "https" else None
            ),
            response_time_ms=_response_time(metadata.get("response_time_ms")),
        ),
    )


def _audit_row(row: sqlite3.Row) -> AuditEvent:
    return AuditEvent(
        event_id=row["event_id"],
        occurred_at=row["occurred_at"],
        allowed=row["allowed"],
        kind=row["kind"] if row["kind"] in AUDIT_KINDS else "unrecognized",
        reason=row["reason"] if row["reason"] in AUDIT_REASONS else "unrecognized",
    )


def _revision_row(row: sqlite3.Row) -> RevisionSummary:
    return RevisionSummary(
        revision=row["revision"],
        approved_at=row["approved_at"],
        expires_at=row["expires_at"],
        reason=row["reason"] if row["reason"] in APPROVAL_REASONS else "unrecognized",
    )


def _time_conditions(
    query: TimeRangeQuery, column: str, where: list[str], params: list[object]
) -> None:
    if query.from_ is not None and query.to is not None:
        where.extend([f"{column} >= ?", f"{column} < ?"])
        params.extend([utc_text(query.from_), utc_text(query.to)])


class DashboardRepository:
    """Query a single per-request SQLite snapshot."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._now = datetime.now(UTC)

    def assessments(self, query: AssessmentQuery) -> Page[AssessmentSummary]:
        source = f"FROM ({_ASSESSMENTS})"
        now = utc_text(self._now)
        params: list[object] = [now, now]
        if query.scope_status is not None:
            source += " WHERE scope_status = ?"
            params.append(query.scope_status)
        sort = {"approved_at": "approved_at", "expires_at": "expires_at"}[query.sort]
        return _page(
            self._conn,
            fields="*",
            source=source,
            params=params,
            order=f"{sort} {_DIRECTIONS[query.direction]}, assessment_id ASC",
            page=query.page,
            size=query.page_size,
            project=lambda row: AssessmentSummary.model_validate(dict(row)),
        )

    def assessment(self, assessment_id: UUID) -> AssessmentSummary:
        now = utc_text(self._now)
        row = self._conn.execute(
            _ASSESSMENTS + " WHERE a.assessment_id = ?", (now, now, str(assessment_id))
        ).fetchone()
        if row is None:
            raise not_found("assessment")
        return AssessmentSummary.model_validate(dict(row))

    def hostnames(self, assessment_id: UUID, query: HostnameQuery) -> ScopedPage[HostnameSummary]:
        assessment = self.assessment(assessment_id)
        where = ["f.assessment_id = ?"]
        params: list[object] = [str(assessment_id)]
        if query.q is not None:
            where.append("instr(f.hostname, lower(?)) > 0")
            params.append(query.q)
        if query.source is not None:
            where.append(
                "EXISTS (SELECT 1 FROM hostname_observations p WHERE "
                "(p.assessment_id, p.hostname) = (f.assessment_id, f.hostname) AND p.source = ?)"
            )
            params.append(query.source)
        if query.has_observation is not None:
            where.append(
                """EXISTS (SELECT 1 FROM http_observations o
                WHERE (o.assessment_id, o.hostname) = (f.assessment_id, f.hostname)) = ?"""
            )
            params.append(query.has_observation)
        if query.decision == "rejected":
            where.append("0 = 1")
        sort = {"hostname": "f.hostname", "first_seen_at": "f.first_seen_at"}[query.sort]
        page = _page(
            self._conn,
            fields=_HOST_FIELDS,
            source="FROM hostname_findings f WHERE " + " AND ".join(where),
            params=params,
            order=f"{sort} {_DIRECTIONS[query.direction]}, f.hostname ASC",
            page=query.page,
            size=query.page_size,
            project=lambda row: self._hostname_row(assessment_id, row),
        )
        return ScopedPage[HostnameSummary](**self._context(assessment), **page.model_dump())

    def _hostname_row(self, assessment_id: UUID, row: sqlite3.Row) -> HostnameSummary:
        hostname = hostname_value(row["hostname"])
        sources = self._conn.execute(
            """SELECT DISTINCT source FROM hostname_observations
            WHERE assessment_id = ? AND hostname = ? ORDER BY source LIMIT 3""",
            (str(assessment_id), hostname),
        )
        return HostnameSummary(
            **(dict(row) | {"hostname": hostname}),
            sources_preview=[safe for (value,) in sources if (safe := source_label(value))],
        )

    def hostname_detail(
        self, assessment_id: UUID, host: str, query: HostnameDetailQuery
    ) -> HostnameDetail:
        assessment = self.assessment(assessment_id)
        params: list[object] = [str(assessment_id), host]
        row = self._conn.execute(
            f"SELECT {_HOST_FIELDS} FROM hostname_findings f "
            "WHERE f.assessment_id = ? AND f.hostname = ?",
            params,
        ).fetchone()
        if row is None:
            raise not_found("hostname")
        provenance = _page(
            self._conn,
            fields="source, original_hostname, observed_at",
            source="FROM hostname_observations WHERE assessment_id = ? AND hostname = ?",
            params=params,
            order="observed_at DESC, source ASC, original_hostname ASC",
            page=query.provenance_page,
            size=query.page_size,
            project=lambda item: self._provenance_row(host, item),
        )
        observations = _page(
            self._conn,
            fields="*",
            source=f"FROM ({_HTTP_ROWS}) WHERE assessment_id = ? AND hostname = ?",
            params=params,
            order="observed_at DESC, observation_id DESC",
            page=query.observation_page,
            size=query.page_size,
            project=_http_row,
        )
        return HostnameDetail(
            **self._context(assessment),
            hostname=self._hostname_row(assessment_id, row),
            provenance=provenance,
            observations=observations,
        )

    @staticmethod
    def _provenance_row(host: str, row: sqlite3.Row) -> HostnameProvenance:
        original = row["original_hostname"]
        try:
            if hostname_value(original) != host:
                original = None
        except ValueError:
            original = None
        return HostnameProvenance(
            source=source_label(row["source"]),
            original_hostname=original,
            observed_at=row["observed_at"],
        )

    def observations(
        self, assessment_id: UUID, query: ObservationQuery
    ) -> ScopedPage[HTTPObservation]:
        assessment = self.assessment(assessment_id)
        where = ["assessment_id = ?"]
        params: list[object] = [str(assessment_id)]
        for column, value in (
            ("hostname", query.hostname),
            ("scheme", query.scheme),
            ("outcome", query.outcome),
            ("http_status", query.http_status),
            ("tls_status", query.tls_status),
        ):
            if value is not None:
                where.append(f"{column} = ?")
                params.append(value)
        if query.status_family is not None:
            start = _STATUS_START[query.status_family]
            where.append("http_status >= ? AND http_status < ?")
            params.extend([start, start + 100])
        _time_conditions(query, "observed_at", where, params)
        sort = {"observed_at": "observed_at", "hostname": "hostname", "http_status": "http_status"}[
            query.sort
        ]
        null_order = "(http_status IS NULL) ASC, " if sort == "http_status" else ""
        direction = _DIRECTIONS[query.direction]
        page = _page(
            self._conn,
            fields="*",
            source=f"FROM ({_HTTP_ROWS}) WHERE " + " AND ".join(where),
            params=params,
            order=f"{null_order}{sort} {direction}, observation_id {direction}",
            page=query.page,
            size=query.page_size,
            project=_http_row,
        )
        return ScopedPage[HTTPObservation](**self._context(assessment), **page.model_dump())

    def audit(self, assessment_id: UUID, query: AuditQuery) -> ScopedPage[AuditEvent]:
        assessment = self.assessment(assessment_id)
        if query.revision is not None and query.revision != assessment.revision:
            raise not_found("scope_revision")
        where = [_AUDIT_SCOPE]
        params = self._audit_binding(assessment)
        if query.kind is not None:
            where.append("kind = ?")
            params.append(query.kind)
        if query.reason is not None:
            where.append("reason = ?")
            params.append(query.reason)
        if query.decision == "unrecorded":
            where.append("allowed IS NULL")
        elif query.decision is not None:
            where.append("allowed = ?")
            params.append(query.decision == "allowed")
        _time_conditions(query, "occurred_at", where, params)
        direction = _DIRECTIONS[query.direction]
        page = _page(
            self._conn,
            fields=_AUDIT_FIELDS,
            source="FROM audit_events WHERE " + " AND ".join(where),
            params=params,
            order=f"occurred_at {direction}, event_id {direction}",
            page=query.page,
            size=query.page_size,
            project=_audit_row,
        )
        return ScopedPage[AuditEvent](**self._context(assessment), **page.model_dump())

    def overview(self, assessment_id: UUID, days: int) -> Overview:
        assessment = self.assessment(assessment_id)
        identifier = str(assessment_id)
        audit_params = self._audit_binding(assessment)
        coverage = self._conn.execute(
            """SELECT COUNT(*) AS accepted,
              SUM(EXISTS (SELECT 1 FROM http_observations o
              WHERE (o.assessment_id, o.hostname) = (f.assessment_id, f.hostname))) AS observed
            FROM hostname_findings f WHERE f.assessment_id = ?""",
            (identifier,),
        ).fetchone()
        audit_counts = self._conn.execute(
            f"""SELECT COUNT(*) AS total,
                SUM(kind = 'hostname_import' AND allowed = 0) AS rejected
                FROM audit_events WHERE {_AUDIT_SCOPE}""",
            audit_params,
        ).fetchone()
        response_counts = dict.fromkeys(_STATUS_FAMILIES, 0)
        http_rows = self._conn.execute(
            "SELECT http_status, COUNT(*) FROM http_observations "
            "WHERE assessment_id = ? GROUP BY http_status",
            (identifier,),
        ).fetchall()
        for status, count in http_rows:
            if status is not None and 100 <= status <= 599:
                response_counts[_STATUS_FAMILIES[status // 100 - 1]] += count
        outcomes = cast(
            dict[Outcome, int], dict.fromkeys(("reachable", "unreachable", "failed"), 0)
        )
        for outcome, count in self._conn.execute(
            """SELECT outcome, COUNT(*) FROM (
                SELECT outcome, ROW_NUMBER() OVER (PARTITION BY hostname, scheme
                ORDER BY observed_at DESC, observation_id DESC) AS position
                FROM http_observations WHERE assessment_id = ?
            ) WHERE position = 1 GROUP BY outcome""",
            (identifier,),
        ):
            if outcome in outcomes:
                outcomes[outcome] = count
        sources = self._conn.execute(
            """SELECT source, COUNT(DISTINCT hostname) AS hostname_count
            FROM hostname_observations WHERE assessment_id = ?
            GROUP BY source ORDER BY hostname_count DESC, source ASC LIMIT 8""",
            (identifier,),
        )
        recent = self._conn.execute(
            f"""SELECT {_AUDIT_FIELDS} FROM audit_events WHERE {_AUDIT_SCOPE}
            ORDER BY occurred_at DESC, event_id DESC LIMIT 10""",
            audit_params,
        ).fetchall()
        observed = coverage["observed"] or 0
        return Overview(
            **self._context(assessment),
            assessment=assessment,
            scope=self._scope(assessment),
            totals=OverviewTotals(
                accepted_hostnames=coverage["accepted"],
                hostnames_with_http=observed,
                hostnames_without_http=coverage["accepted"] - observed,
                http_observations=sum(row[1] for row in http_rows),
                hostname_rejection_decisions=audit_counts["rejected"] or 0,
                audit_events=audit_counts["total"],
            ),
            http_response_counts=response_counts,
            hostname_sources=[
                SourceCount(source=safe, hostname_count=count)
                for value, count in sources
                if (safe := source_label(value))
            ],
            endpoint_outcomes=outcomes,
            recent_audit=[_audit_row(row) for row in recent],
            daily_counts=self._daily_counts(assessment, days),
        )

    def _scope(self, assessment: AssessmentSummary) -> ScopeDetails:
        key = (str(assessment.scope_id), assessment.revision)
        row = self._conn.execute(
            """SELECT revision, approved_at, expires_at, reason, acknowledged, rules
            FROM scope_revisions WHERE scope_id = ? AND revision = ?""",
            key,
        ).fetchone()
        history = self._conn.execute(
            """SELECT revision, approved_at, expires_at, reason FROM scope_revisions
            WHERE scope_id = ? AND revision <= ? ORDER BY revision DESC LIMIT 20""",
            key,
        )
        count = self._conn.execute(
            "SELECT COUNT(*) FROM scope_revisions WHERE scope_id = ? AND revision <= ?", key
        ).fetchone()[0]
        return ScopeDetails(
            pinned=_revision_row(row),
            acknowledged=bool(row["acknowledged"]),
            rules=ScopeRules.model_validate_json(row["rules"]),
            history=[_revision_row(item) for item in history],
            history_total=count,
        )

    def _daily_counts(self, assessment: AssessmentSummary, days: int) -> list[DailyCount]:
        today = self._now.date()
        first = today - timedelta(days=days - 1)
        start, end = (
            utc_text(datetime.combine(value, time.min, tzinfo=UTC))
            for value in (first, today + timedelta(days=1))
        )
        identifier = str(assessment.assessment_id)
        queries = (
            ("hostname_findings", "first_seen_at", "assessment_id = ?", [identifier]),
            ("http_observations", "observed_at", "assessment_id = ?", [identifier]),
            ("audit_events", "occurred_at", _AUDIT_SCOPE, self._audit_binding(assessment)),
        )
        counts = [
            dict(
                self._conn.execute(
                    f"""SELECT substr({column}, 1, 10), COUNT(*) FROM {table}
                WHERE {where} AND {column} >= ? AND {column} < ?
                GROUP BY substr({column}, 1, 10)""",
                    [*params, start, end],
                )
            )
            for table, column, where, params in queries
        ]
        dates = [first + timedelta(days=index) for index in range(days)]
        return [
            DailyCount(
                date=day,
                hostnames_first_seen=counts[0].get(day.isoformat(), 0),
                http_observations=counts[1].get(day.isoformat(), 0),
                audit_events=counts[2].get(day.isoformat(), 0),
            )
            for day in dates
        ]

    @staticmethod
    def _context(assessment: AssessmentSummary) -> dict[str, UUID | int]:
        return {
            "assessment_id": assessment.assessment_id,
            "scope_id": assessment.scope_id,
            "revision": assessment.revision,
        }

    @staticmethod
    def _audit_binding(assessment: AssessmentSummary) -> list[object]:
        return [str(assessment.assessment_id), str(assessment.scope_id), assessment.revision]
