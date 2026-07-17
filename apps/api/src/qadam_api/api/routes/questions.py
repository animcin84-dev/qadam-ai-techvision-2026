"""Evidence-bound questions and landlord negotiation drafts."""

from __future__ import annotations

import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from qadam_api.api.dependencies import get_repository
from qadam_api.api.problem import problem
from qadam_api.api.routes.analyses import require_record
from qadam_api.domain import Citation, ClauseType
from qadam_api.repositories.base import AnalysisRepository, QuestionRecord

router = APIRouter(prefix="/api/v1/analyses", tags=["questions"])

_QUESTION_FAMILIES: dict[ClauseType, set[str]] = {
    ClauseType.DEPOSIT: {"депозит", "залог", "возврат"},
    ClauseType.RENT: {"аренд", "найм", "плат", "стоим"},
    ClauseType.RENT_CHANGE: {"повыс", "измен", "аренд"},
    ClauseType.TERMINATION: {"растор", "высел", "прекращ"},
    ClauseType.UTILITIES: {"коммун", "свет", "вода", "интернет"},
    ClauseType.REPAIRS: {"ремонт", "полом", "повреж"},
    ClauseType.LANDLORD_ACCESS: {"войти", "доступ", "хозяин", "арендодатель"},
}


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class QuestionAnswer(BaseModel):
    answer: str
    supported: bool
    citations: list[Citation]


class NegotiationRequest(BaseModel):
    finding_id: UUID
    tone: Literal["polite", "direct"] = "polite"


class NegotiationResponse(BaseModel):
    finding_id: UUID
    message: str


def _matching_categories(question: str) -> set[ClauseType]:
    normalized = question.casefold()
    return {
        category
        for category, stems in _QUESTION_FAMILIES.items()
        if any(re.search(re.escape(stem), normalized) for stem in stems)
    }


@router.post("/{analysis_id}/questions", response_model=QuestionAnswer)
def ask_question(
    analysis_id: UUID,
    payload: QuestionRequest,
    repository: Annotated[AnalysisRepository, Depends(get_repository)],
    token: Annotated[str | None, Header(alias="X-Analysis-Token")] = None,
) -> QuestionAnswer | JSONResponse:
    record = require_record(analysis_id=analysis_id, token=token, repository=repository)
    if isinstance(record, JSONResponse):
        return record

    categories = _matching_categories(payload.question)
    findings = [item for item in record.report.findings if item.category in categories]
    if not findings:
        answer = QuestionAnswer(
            answer=(
                "Не могу подтвердить ответ по этому вопросу материалами договора. "
                "Задайте вопрос об условиях загруженного договора найма."
            ),
            supported=False,
            citations=[],
        )
    else:
        finding = findings[0]
        answer = QuestionAnswer(
            answer=(
                f"{finding.title}. По договору: {finding.explanation} "
                f"Следующий шаг: {finding.action}"
            ),
            supported=True,
            citations=finding.citations,
        )
    repository.save_question(
        QuestionRecord.create(
            analysis_id=analysis_id,
            question=payload.question,
            supported=answer.supported,
        )
    )
    return answer


@router.post("/{analysis_id}/negotiation", response_model=NegotiationResponse)
def create_negotiation_message(
    analysis_id: UUID,
    payload: NegotiationRequest,
    repository: Annotated[AnalysisRepository, Depends(get_repository)],
    token: Annotated[str | None, Header(alias="X-Analysis-Token")] = None,
) -> NegotiationResponse | JSONResponse:
    record = require_record(analysis_id=analysis_id, token=token, repository=repository)
    if isinstance(record, JSONResponse):
        return record
    finding = next((item for item in record.report.findings if item.id == payload.finding_id), None)
    if finding is None:
        return problem(
            status=404,
            code="finding_not_found",
            title="Пункт не найден",
            detail="Выберите пункт из текущего отчёта.",
        )
    greeting = "Здравствуйте! Подскажите, пожалуйста," if payload.tone == "polite" else "Уточните:"
    return NegotiationResponse(
        finding_id=finding.id,
        message=f"{greeting} {finding.landlord_question} Предлагаю закрепить это в договоре.",
    )
