"""Application dependency wiring kept replaceable for tests and deployments."""

from __future__ import annotations

from functools import lru_cache

from qadam_api.analysis.orchestrator import AnalysisOrchestrator
from qadam_api.legal.corpus import load_corpus
from qadam_api.legal.retriever import HybridRetriever
from qadam_api.providers.embeddings import DeterministicHashEmbedding
from qadam_api.providers.explanations import DeterministicExplanationProvider
from qadam_api.repositories.base import AnalysisRepository
from qadam_api.repositories.memory import InMemoryRepository
from qadam_api.repositories.postgres import PostgresRepository
from qadam_api.settings import get_settings


@lru_cache
def get_repository() -> AnalysisRepository:
    settings = get_settings()
    if settings.database_url:
        repository = PostgresRepository.from_url(settings.database_url)
        repository.create_schema()
        return repository
    return InMemoryRepository()


@lru_cache
def get_orchestrator() -> AnalysisOrchestrator:
    chunks = load_corpus(get_settings().legal_corpus_path)
    return AnalysisOrchestrator(
        retriever=HybridRetriever(
            chunks=chunks,
            embeddings=DeterministicHashEmbedding(dimensions=128),
        ),
        explanation_provider=DeterministicExplanationProvider(),
    )
