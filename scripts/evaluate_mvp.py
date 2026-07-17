#!/usr/bin/env python3
"""Measure the deterministic QADAM pipeline against committed synthetic fixtures."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from time import perf_counter_ns
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api/src"))

from qadam_api.analysis.clause_extractor import extract_clauses  # noqa: E402
from qadam_api.analysis.orchestrator import AnalysisOrchestrator  # noqa: E402
from qadam_api.documents.parser import parse_document  # noqa: E402
from qadam_api.documents.validation import validate_upload  # noqa: E402
from qadam_api.domain import AnalysisStatus, ClauseType, Severity  # noqa: E402
from qadam_api.legal.corpus import load_corpus, load_manifest  # noqa: E402
from qadam_api.legal.reranker import rerank_results  # noqa: E402
from qadam_api.legal.retriever import HybridRetriever, RetrievalQuery  # noqa: E402
from qadam_api.providers.embeddings import DeterministicHashEmbedding  # noqa: E402
from qadam_api.providers.explanations import DeterministicExplanationProvider  # noqa: E402


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, math.ceil(fraction * len(ordered)) - 1)
    return ordered[index]


def _orchestrator(corpus_root: Path) -> AnalysisOrchestrator:
    return AnalysisOrchestrator(
        retriever=HybridRetriever(
            chunks=load_corpus(corpus_root),
            embeddings=DeterministicHashEmbedding(dimensions=128),
        ),
        explanation_provider=DeterministicExplanationProvider(),
    )


def evaluate(*, runs_per_document: int) -> dict[str, Any]:
    corpus_root = ROOT / "corpus/legal"
    manifest = load_manifest(corpus_root / "manifest.json")
    labels = json.loads((ROOT / "demo/contracts/labels.json").read_text(encoding="utf-8"))
    retrieval_fixture = json.loads(
        (ROOT / "evaluation/retrieval_cases.json").read_text(encoding="utf-8")
    )
    orchestrator = _orchestrator(corpus_root)

    document_results: list[dict[str, Any]] = []
    latencies_ms: list[float] = []
    expected_total = 0
    recovered_total = 0
    finding_total = 0
    cited_total = 0
    grounded_total = 0
    high_priority_total = 0
    high_priority_cited_total = 0
    completed_total = 0

    for document_label in labels["documents"]:
        source_name = Path(document_label["file"])
        demo_path = ROOT / "demo/contracts" / source_name.with_suffix(".pdf")
        upload = validate_upload(filename=demo_path.name, content=demo_path.read_bytes())
        clauses = extract_clauses(parse_document(upload))
        extracted_types = {clause.type.value for clause in clauses}
        expected_types = set(document_label["expected_clause_types"])
        recovered = expected_types & extracted_types
        expected_total += len(expected_types)
        recovered_total += len(recovered)

        report = None
        run_latencies: list[float] = []
        for _ in range(runs_per_document):
            started = perf_counter_ns()
            report = orchestrator.analyze(upload).report
            elapsed_ms = (perf_counter_ns() - started) / 1_000_000
            run_latencies.append(elapsed_ms)
            latencies_ms.append(elapsed_ms)

        assert report is not None
        completed_total += report.status is AnalysisStatus.COMPLETED
        finding_total += len(report.findings)
        cited_total += sum(bool(finding.citations) for finding in report.findings)
        grounded_total += sum(finding.clause is not None for finding in report.findings)
        high_priority = [
            finding for finding in report.findings if finding.severity is Severity.HIGH
        ]
        high_priority_total += len(high_priority)
        high_priority_cited_total += sum(bool(finding.citations) for finding in high_priority)
        document_results.append(
            {
                "file": demo_path.name,
                "expected_clause_types": len(expected_types),
                "recovered_clause_types": len(recovered),
                "clause_recall": round(len(recovered) / len(expected_types), 4),
                "findings": len(report.findings),
                "status": report.status.value,
                "latency_median_ms": round(statistics.median(run_latencies), 2),
            }
        )

    retriever = HybridRetriever(
        chunks=load_corpus(corpus_root),
        embeddings=DeterministicHashEmbedding(dimensions=128),
    )
    retrieval_hits = 0
    for case in retrieval_fixture["cases"]:
        query = RetrievalQuery(
            text=case["text"],
            clause_type=ClauseType(case["clause_type"]),
            language="ru",
        )
        results = rerank_results(query, retriever.search(query, limit=10))[:5]
        returned_ids = {result.chunk.id for result in results}
        retrieval_hits += bool(returned_ids & set(case["expected_ids"]))

    document_count = len(document_results)
    retrieval_count = len(retrieval_fixture["cases"])
    micro_recall = recovered_total / expected_total
    citation_coverage = cited_total / finding_total if finding_total else 1.0
    grounded_rate = grounded_total / finding_total if finding_total else 1.0
    high_priority_citation_coverage = (
        high_priority_cited_total / high_priority_total if high_priority_total else 1.0
    )
    hit_at_5 = retrieval_hits / retrieval_count
    latency_p95_ms = _percentile(latencies_ms, 0.95)
    gates = {
        "all_documents_completed": completed_total == document_count,
        "clause_micro_recall_at_least_0_90": micro_recall >= 0.90,
        "retrieval_hit_at_5_at_least_0_90": hit_at_5 >= 0.90,
        "high_priority_citation_coverage_equals_1": high_priority_citation_coverage == 1.0,
        "grounded_clause_rate_equals_1": grounded_rate == 1.0,
        "pipeline_p95_below_2000_ms": latency_p95_ms < 2_000,
    }

    return {
        "scope": "deterministic in-process pipeline; excludes HTTP, queue, DB and network",
        "corpus": {
            "version": manifest.version,
            "snapshot_date": manifest.snapshot_date.isoformat(),
            "chunks": len(load_corpus(corpus_root)),
        },
        "dataset": {
            "name": labels["dataset"],
            "synthetic": labels["synthetic"],
            "documents": document_count,
            "runs_per_document": runs_per_document,
        },
        "clause_extraction": {
            "expected_families": expected_total,
            "recovered_families": recovered_total,
            "micro_recall": round(micro_recall, 4),
        },
        "retrieval": {
            "queries": retrieval_count,
            "hits_at_5": retrieval_hits,
            "hit_at_5": round(hit_at_5, 4),
        },
        "grounding": {
            "findings": finding_total,
            "findings_with_citations": cited_total,
            "citation_coverage": round(citation_coverage, 4),
            "high_priority_findings": high_priority_total,
            "high_priority_findings_with_citations": high_priority_cited_total,
            "high_priority_citation_coverage": round(high_priority_citation_coverage, 4),
            "findings_with_clause_evidence": grounded_total,
            "grounded_clause_rate": round(grounded_rate, 4),
        },
        "latency": {
            "samples": len(latencies_ms),
            "median_ms": round(statistics.median(latencies_ms), 2),
            "p95_ms": round(latency_p95_ms, 2),
        },
        "documents": document_results,
        "gates": gates,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs-per-document", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.runs_per_document < 1:
        parser.error("--runs-per-document must be at least 1")

    result = evaluate(runs_per_document=args.runs_per_document)
    rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0 if all(result["gates"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
