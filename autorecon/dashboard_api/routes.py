"""The seven assessment dashboard GET endpoints."""

from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import ValidationError

from autorecon import __version__
from autorecon.dashboard_api.database import ReadOnlyDatabase
from autorecon.dashboard_api.errors import DashboardError, DatabaseUnavailable
from autorecon.dashboard_api.repository import DashboardRepository
from autorecon.dashboard_api.schemas import (
    AssessmentQuery,
    AssessmentSummary,
    AuditEvent,
    AuditQuery,
    Health,
    HostnameDetail,
    HostnameDetailQuery,
    HostnameQuery,
    HostnameSummary,
    HTTPObservation,
    ObservationQuery,
    Overview,
    OverviewQuery,
    Page,
    ScopedPage,
    hostname_value,
)

router = APIRouter(prefix="/api")
AssessmentID = Annotated[
    str, Path(pattern=r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
]


def database_for(request: Request) -> ReadOnlyDatabase:
    return request.app.state.database


def _read[T](database: ReadOnlyDatabase, query: Callable[[DashboardRepository], T]) -> T:
    """Open and consume the connection on the calling route's worker thread."""
    try:
        with database.connect() as connection:
            return query(DashboardRepository(connection))
    except (ValidationError, ValueError):
        raise DatabaseUnavailable("incompatible") from None


Database = Annotated[ReadOnlyDatabase, Depends(database_for)]


@router.get("/health")
def health(database: Database, response: Response) -> Health:
    state = database.status()
    ready = state == "ready"
    response.status_code = 200 if ready else 503
    return Health(
        status="ok" if ready else "unavailable", database_status=state, api_version=__version__
    )


@router.get("/assessments")
def assessments(
    query: Annotated[AssessmentQuery, Query()], database: Database
) -> Page[AssessmentSummary]:
    return _read(database, lambda repository: repository.assessments(query))


@router.get("/assessments/{assessment_id}/overview")
def overview(
    assessment_id: AssessmentID, query: Annotated[OverviewQuery, Query()], database: Database
) -> Overview:
    return _read(database, lambda repository: repository.overview(UUID(assessment_id), query.days))


@router.get("/assessments/{assessment_id}/hostnames")
def hostnames(
    assessment_id: AssessmentID, query: Annotated[HostnameQuery, Query()], database: Database
) -> ScopedPage[HostnameSummary]:
    return _read(database, lambda repository: repository.hostnames(UUID(assessment_id), query))


@router.get("/assessments/{assessment_id}/hostnames/{hostname}")
def hostname_detail(
    assessment_id: AssessmentID,
    hostname: Annotated[str, Path(max_length=254)],
    query: Annotated[HostnameDetailQuery, Query()],
    database: Database,
) -> HostnameDetail:
    try:
        normalized = hostname_value(hostname)
    except ValueError:
        raise DashboardError(422, "invalid_input", "Invalid hostname.") from None
    return _read(
        database,
        lambda repository: repository.hostname_detail(UUID(assessment_id), normalized, query),
    )


@router.get("/assessments/{assessment_id}/observations")
def observations(
    assessment_id: AssessmentID, query: Annotated[ObservationQuery, Query()], database: Database
) -> ScopedPage[HTTPObservation]:
    return _read(database, lambda repository: repository.observations(UUID(assessment_id), query))


@router.get("/assessments/{assessment_id}/audit")
def audit(
    assessment_id: AssessmentID, query: Annotated[AuditQuery, Query()], database: Database
) -> ScopedPage[AuditEvent]:
    return _read(database, lambda repository: repository.audit(UUID(assessment_id), query))
