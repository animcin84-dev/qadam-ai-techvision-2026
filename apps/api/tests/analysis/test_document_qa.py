from __future__ import annotations

import hashlib

import pytest

from qadam_api.analysis.document_qa import rank_document_evidence
from qadam_api.documents.types import DocumentEvidenceBlock


def evidence(index: int, text: str, page: int | None = 1) -> DocumentEvidenceBlock:
    return DocumentEvidenceBlock(
        block_index=index,
        source_block_index=index,
        text=text,
        kind="page_text",
        page_number=page,
        checksum_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )


BLOCKS = (
    evidence(0, "Объект аренды расположен в городе Караганда, улица Ермекова."),
    evidence(1, "Срок найма составляет одиннадцать месяцев с 1 августа 2026 года."),
    evidence(2, "Ежемесячная плата составляет 214 000 тенге."),
    evidence(3, "Арендатор вправе проживать с одной домашней кошкой."),
    evidence(4, "Воду и электричество оплачивает арендатор."),
    evidence(5, "Депозит возвращается в течение семи рабочих дней."),
    evidence(6, "Арендодатель предупреждает о визите не менее чем за 24 часа."),
    evidence(7, "Жалдау ақысы айына 190 000 теңге мөлшерінде төленеді."),
)


def test_ranks_inflected_russian_fact_from_unseen_document() -> None:
    matches = rank_document_evidence("В каком городе находится квартира?", BLOCKS)

    assert matches
    assert matches[0].block.block_index == 0
    assert matches[0].score >= 0.35


def test_ranks_non_catalogue_pet_condition() -> None:
    matches = rank_document_evidence("Можно ли проживать с кошкой?", BLOCKS)

    assert matches[0].block.block_index == 3


@pytest.mark.parametrize(
    ("question", "expected_index"),
    [
        ("Какой срок аренды?", 1),
        ("Сколько составляет ежемесячная плата?", 2),
        ("Кто оплачивает воду и электричество?", 4),
        ("Когда возвращают депозит?", 5),
        ("За сколько часов хозяин предупреждает о визите?", 6),
        ("Жалдау ақысы қанша?", 7),
        ("Что начинается 1 августа 2026 года?", 1),
    ],
)
def test_ranks_labelled_rental_facts(question: str, expected_index: int) -> None:
    matches = rank_document_evidence(question, BLOCKS)

    assert matches
    assert matches[0].block.block_index == expected_index


def test_rejects_unrelated_question() -> None:
    assert rank_document_evidence("Какие акции купить завтра?", BLOCKS) == ()


def test_attaches_condition_after_a_short_heading() -> None:
    blocks = (
        evidence(10, "Срок найма", page=2),
        evidence(11, "Одиннадцать месяцев с 1 августа 2026 года.", page=2),
    )

    matches = rank_document_evidence("Какой срок найма?", blocks)

    assert matches[0].block.block_index == 10
    assert matches[1].block.block_index == 11
    assert matches[1].adjacent is True
