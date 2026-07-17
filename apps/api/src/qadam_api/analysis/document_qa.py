"""Evidence-first question retrieval over masked rental documents."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field

from qadam_api.documents.types import DocumentEvidenceBlock

WORD_RE = re.compile(r"[0-9]+(?:[ .,-][0-9]+)*|[а-яәіңғүұқөһёa-z]+", re.IGNORECASE)
STOP_WORDS = {
    "а",
    "в",
    "во",
    "где",
    "и",
    "или",
    "к",
    "как",
    "какая",
    "какие",
    "какой",
    "когда",
    "кто",
    "ли",
    "мне",
    "на",
    "по",
    "про",
    "с",
    "сколько",
    "со",
    "у",
    "что",
    "это",
    "этот",
    "договор",
    "договоре",
    "условие",
    "условия",
    "указан",
    "указана",
    "указано",
    "қанша",
}
SUFFIXES = (
    "иями",
    "ами",
    "ями",
    "ого",
    "ему",
    "ому",
    "ыми",
    "ими",
    "ий",
    "ый",
    "ая",
    "ое",
    "ее",
    "ов",
    "ев",
    "ам",
    "ям",
    "ах",
    "ях",
    "ом",
    "ем",
    "ы",
    "и",
    "а",
    "я",
    "у",
    "ю",
    "е",
)
SYNONYMS = (
    frozenset({"аренд", "найм"}),
    frozenset({"хозяин", "арендодател"}),
    frozenset({"квартир", "помещен", "жиль", "объект"}),
    frozenset({"плат", "цен", "стоим"}),
    frozenset({"визит", "посещен", "доступ"}),
)
MIN_SCORE = 0.35


class EvidenceMatch(BaseModel):
    """A masked evidence block ranked for a document question."""

    block: DocumentEvidenceBlock
    score: float = Field(ge=0.0, le=1.0)
    adjacent: bool = False


def _stem(token: str) -> str:
    normalized = token.casefold().replace("ё", "е")
    if normalized.isdigit() or len(normalized) <= 4:
        return normalized
    for suffix in SUFFIXES:
        if normalized.endswith(suffix) and len(normalized) - len(suffix) >= 4:
            return normalized[: -len(suffix)]
    return normalized


def _tokens(text: str) -> tuple[str, ...]:
    return tuple(
        stemmed
        for token in WORD_RE.findall(text.casefold())
        if token not in STOP_WORDS
        if (stemmed := _stem(token)) not in STOP_WORDS
    )


def _expand(tokens: tuple[str, ...]) -> set[str]:
    expanded = set(tokens)
    for group in SYNONYMS:
        if expanded & group:
            expanded.update(group)
    return expanded


def _trigrams(token: str) -> set[str]:
    padded = f"  {token} "
    return {padded[index : index + 3] for index in range(len(padded) - 2)}


def _character_score(query: set[str], block: set[str]) -> float:
    if not query or not block:
        return 0.0
    similarities = []
    for query_token in query:
        query_grams = _trigrams(query_token)
        similarities.append(
            max(
                len(query_grams & _trigrams(block_token))
                / len(query_grams | _trigrams(block_token))
                for block_token in block
            )
        )
    return sum(similarities) / len(similarities)


def rank_document_evidence(
    question: str,
    blocks: tuple[DocumentEvidenceBlock, ...],
    *,
    limit: int = 3,
) -> tuple[EvidenceMatch, ...]:
    """Return deterministic evidence candidates or no result below the support threshold."""

    query = _expand(_tokens(question))
    if not query:
        return ()
    ranked: list[EvidenceMatch] = []
    for block in blocks:
        block_tokens = _expand(_tokens(block.text))
        overlap = len(query & block_tokens) / len(query)
        character = _character_score(query, block_tokens)
        exact_numbers = set(re.findall(r"\d+", question)) & set(re.findall(r"\d+", block.text))
        numeric_boost = min(0.1, 0.05 * len(exact_numbers))
        score = min(1.0, 0.7 * overlap + 0.3 * character + numeric_boost)
        if score >= MIN_SCORE:
            ranked.append(EvidenceMatch(block=block, score=round(score, 4)))
    ranked.sort(key=lambda item: (-item.score, item.block.block_index))
    selected = ranked[:limit]
    if selected and not re.search(r"[.!?]$", selected[0].block.text.strip()):
        next_index = selected[0].block.block_index + 1
        neighbor = next((block for block in blocks if block.block_index == next_index), None)
        if neighbor is not None and all(item.block.block_index != next_index for item in selected):
            selected.insert(
                1,
                EvidenceMatch(
                    block=neighbor,
                    score=round(max(MIN_SCORE, selected[0].score * 0.8), 4),
                    adjacent=True,
                ),
            )
    return tuple(selected[:limit])
