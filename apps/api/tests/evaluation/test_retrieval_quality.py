from pathlib import Path

import pytest

from qadam_api.domain import ClauseType
from qadam_api.legal.corpus import load_corpus
from qadam_api.legal.reranker import rerank_results
from qadam_api.legal.retriever import HybridRetriever, RetrievalQuery
from qadam_api.providers.embeddings import DeterministicHashEmbedding

CORPUS_ROOT = Path(__file__).parents[4] / "corpus/legal"

CASES: tuple[tuple[str, ClauseType, set[str]], ...] = (
    (
        "Какие данные должны точно определять объект аренды?",
        ClauseType.PROPERTY,
        {"civil-542-property-identity"},
    ),
    (
        "Что такое договор имущественного найма?",
        ClauseType.PROPERTY,
        {"civil-540-lease-definition"},
    ),
    ("Что будет, если в договоре не указан срок?", ClauseType.TERM, {"civil-545-unspecified-term"}),
    ("Где фиксируются порядок и срок оплаты?", ClauseType.RENT, {"civil-546-rent-payment"}),
    (
        "В каком состоянии должны передать квартиру?",
        ClauseType.HANDOVER,
        {"civil-547-handover-condition"},
    ),
    (
        "Что делать, если у квартиры обнаружены недостатки?",
        ClauseType.REPAIRS,
        {"civil-548-defects-remedies"},
    ),
    (
        "Кто по умолчанию делает капитальный ремонт?",
        ClauseType.REPAIRS,
        {"civil-552-capital-repair"},
    ),
    (
        "Сохраняется ли аренда при смене собственника?",
        ClauseType.TERMINATION,
        {"civil-559-change-of-owner", "housing-24-change-of-owner"},
    ),
    (
        "Нужен ли письменный договор, если хозяин не живет в квартире?",
        ClauseType.TERM,
        {"housing-24-written-form-and-occupancy"},
    ),
    (
        "Можно ли вселить членов семьи в отдельную съемную квартиру?",
        ClauseType.OCCUPANCY,
        {"housing-24-written-form-and-occupancy"},
    ),
    (
        "Нужно ли согласие хозяина на других жильцов, когда он живет рядом?",
        ClauseType.OCCUPANCY,
        {"housing-25-owner-occupied"},
    ),
    (
        "Есть ли автоматическое продление при проживании собственника?",
        ClauseType.TERM,
        {"housing-25-owner-occupied"},
    ),
    (
        "Когда допустима трансграничная передача персональных данных?",
        ClauseType.OTHER,
        {"personal-data-16-cross-border"},
    ),
    ("Нужно ли согласие на обработку документа?", ClauseType.OTHER, {"personal-data-7-consent"}),
    (
        "Какие принципы конфиденциальности и безопасности действуют?",
        ClauseType.OTHER,
        {"personal-data-5-principles"},
    ),
    (
        "Нужно ли обезличивать данные для исследования?",
        ClauseType.OTHER,
        {"personal-data-17-anonymisation"},
    ),
    (
        "Как в договоре определить оплату коммунальных услуг?",
        ClauseType.UTILITIES,
        {"civil-546-rent-payment"},
    ),
    (
        "Как должны быть определены условия платежа и депозита?",
        ClauseType.DEPOSIT,
        {"civil-546-rent-payment"},
    ),
    (
        "Как прекратить бессрочную аренду недвижимости?",
        ClauseType.TERMINATION,
        {"civil-545-unspecified-term"},
    ),
    (
        "Прекращается ли договор, если квартиру продадут?",
        ClauseType.TERMINATION,
        {"civil-559-change-of-owner", "housing-24-change-of-owner"},
    ),
)


@pytest.mark.parametrize(("text", "clause_type", "expected_ids"), CASES)
def test_retrieval_hits_expected_source_in_top_five(
    text: str, clause_type: ClauseType, expected_ids: set[str]
) -> None:
    retriever = HybridRetriever(
        chunks=load_corpus(CORPUS_ROOT),
        embeddings=DeterministicHashEmbedding(dimensions=128),
    )
    query = RetrievalQuery(text=text, clause_type=clause_type, language="ru")

    results = rerank_results(query, retriever.search(query, limit=10))[:5]

    assert expected_ids & {result.chunk.id for result in results}


def test_retrieval_hit_at_five_threshold() -> None:
    retriever = HybridRetriever(
        chunks=load_corpus(CORPUS_ROOT),
        embeddings=DeterministicHashEmbedding(dimensions=128),
    )
    hits = 0
    for text, clause_type, expected_ids in CASES:
        query = RetrievalQuery(text=text, clause_type=clause_type, language="ru")
        results = rerank_results(query, retriever.search(query, limit=10))[:5]
        hits += bool(expected_ids & {result.chunk.id for result in results})

    assert hits / len(CASES) >= 0.90
