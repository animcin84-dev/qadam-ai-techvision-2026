"""Contract upload, polling, and finding endpoints."""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from qadam_api.analysis.orchestrator import AnalysisOrchestrator
from qadam_api.api.dependencies import get_orchestrator, get_repository
from qadam_api.api.problem import problem
from qadam_api.documents.validation import UploadValidationError, validate_upload
from qadam_api.domain import AnalysisReport, AnalysisStatus, Finding
from qadam_api.repositories.base import AnalysisRecord, AnalysisRepository

router = APIRouter(prefix="/api/v1/analyses", tags=["analyses"])


class AcceptedAnalysis(BaseModel):
    analysis_id: UUID
    access_token: str
    status: AnalysisStatus


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def require_record(
    *,
    analysis_id: UUID,
    token: str | None,
    repository: AnalysisRepository,
) -> AnalysisRecord | JSONResponse:
    if token is None:
        return problem(
            status=401,
            code="access_token_required",
            title="Требуется токен доступа",
            detail="Передайте токен анализа в заголовке X-Analysis-Token.",
        )
    record = repository.get_analysis(analysis_id)
    supplied_hash = token_digest(token)
    if record is None or not secrets.compare_digest(record.access_token_hash, supplied_hash):
        return problem(
            status=404,
            code="analysis_not_found",
            title="Анализ не найден",
            detail="Проверьте идентификатор и токен доступа.",
        )
    return record


@router.post("", response_model=AcceptedAnalysis, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis(
    file: Annotated[UploadFile, File()],
    repository: Annotated[AnalysisRepository, Depends(get_repository)],
    orchestrator: Annotated[AnalysisOrchestrator, Depends(get_orchestrator)],
) -> AcceptedAnalysis | JSONResponse:
    content = await file.read()
    try:
        upload = validate_upload(filename=file.filename or "upload", content=content)
    except UploadValidationError as error:
        http_status = 415 if error.code == "unsupported_type" else 400
        return problem(
            status=http_status,
            code=error.code,
            title="Файл не принят",
            detail=str(error),
        )

    report = orchestrator.analyze(upload)
    access_token = secrets.token_urlsafe(32)
    repository.save_analysis(
        AnalysisRecord(
            report=report,
            access_token_hash=token_digest(access_token),
            document_checksum=upload.checksum_sha256,
            created_at=datetime.now(UTC),
        )
    )
    return AcceptedAnalysis(
        analysis_id=report.id,
        access_token=access_token,
        status=report.status,
    )


@router.get("/{analysis_id}", response_model=AnalysisReport)
def get_analysis(
    analysis_id: UUID,
    repository: Annotated[AnalysisRepository, Depends(get_repository)],
    token: Annotated[str | None, Header(alias="X-Analysis-Token")] = None,
) -> AnalysisReport | JSONResponse:
    record = require_record(analysis_id=analysis_id, token=token, repository=repository)
    return record if isinstance(record, JSONResponse) else record.report


@router.get("/{analysis_id}/findings", response_model=list[Finding])
def get_findings(
    analysis_id: UUID,
    repository: Annotated[AnalysisRepository, Depends(get_repository)],
    token: Annotated[str | None, Header(alias="X-Analysis-Token")] = None,
) -> list[Finding] | JSONResponse:
    record = require_record(analysis_id=analysis_id, token=token, repository=repository)
    return record if isinstance(record, JSONResponse) else record.report.findings
