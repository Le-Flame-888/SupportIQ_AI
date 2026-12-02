from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.answer import generate_answer
from app.config import settings
from app.db import get_connection
from app.reliability import evaluate_record_reliability


def _parse_bool(val: str | None) -> bool:
    return str(val or "").strip().lower() in {"1", "true", "yes", "y"}


def _heading_matches(
    expected_heading: str, retrieved_chunks: list[dict[str, Any]], k: int
) -> bool:
    exp = (expected_heading or "").strip().lower()
    if not exp or exp == "none":
        return False

    candidates = [part.strip() for part in exp.split("|") if part.strip()]
    for ch in retrieved_chunks[:k]:
        meta = ch.get("metadata") or {}
        heading = str(meta.get("heading") or "").strip().lower()
        content = str(ch.get("content") or "").strip().lower()
        if any(c in heading or heading == c or c in content for c in candidates):
            return True
    return False


def _mean_rate(values: list[bool]) -> float | None:
    return round(sum(1 for v in values if v) / len(values), 4) if values else None


def _compute_group_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    answerable_rows = [r for r in rows if r["answerable"]]
    unanswerable_rows = [r for r in rows if not r["answerable"]]

    hit_at_1 = _mean_rate([bool(r["hit@1"]) for r in answerable_rows])
    hit_at_3 = _mean_rate([bool(r["hit@3"]) for r in answerable_rows])
    unanswerable_abstention_rate = _mean_rate(
        [bool(r["abstained"]) for r in unanswerable_rows]
    )
    answerable_abstention_rate = _mean_rate(
        [bool(r["abstained"]) for r in answerable_rows]
    )

    answered_rows = [r for r in answerable_rows if not r["abstained"]]
    citation_presence_rate = _mean_rate(
        [bool(r.get("citation_present")) for r in answered_rows]
    )
    numeric_grounding_rate = _mean_rate(
        [bool(r.get("numeric_grounded")) for r in answered_rows]
    )
    hallucination_rate = _mean_rate(
        [bool(r.get("hallucination_suspected")) for r in rows]
    )
    reliability_pass_rate = _mean_rate([bool(r.get("reliable")) for r in rows])

    fact_cov_vals = [
        float(r["fact_coverage"])
        for r in answered_rows
        if r.get("fact_coverage") is not None
    ]
    avg_fact_coverage = (
        round(sum(fact_cov_vals) / len(fact_cov_vals), 4) if fact_cov_vals else None
    )

    return {
        "total_questions": len(rows),
        "answerable_count": len(answerable_rows),
        "unanswerable_count": len(unanswerable_rows),
        "hit@1": hit_at_1,
        "hit@3": hit_at_3,
        "unanswerable_abstention_rate": unanswerable_abstention_rate,
        "answerable_abstention_rate": answerable_abstention_rate,
        "citation_presence_rate": citation_presence_rate,
        "numeric_grounding_rate": numeric_grounding_rate,
        "avg_fact_coverage": avg_fact_coverage,
        "hallucination_rate": hallucination_rate,
        "reliability_pass_rate": reliability_pass_rate,
    }


def _group_by(
    records: list[dict[str, Any]], key: str
) -> dict[str, dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        buckets[str(rec.get(key) or "unknown")].append(rec)
    return {k: _compute_group_metrics(v) for k, v in sorted(buckets.items())}


def _fmt_metric(val: float | None) -> str:
    return f"{val:.4f}" if val is not None else "n/a"


def _print_breakdown_table(
    title: str, breakdown: dict[str, dict[str, Any]]
) -> None:
    print(f"\nBreakdown by {title}:")
    for group_name, m in breakdown.items():
        print(
            f"  {group_name:<18} | n={m['total_questions']:<2} "
            f"(ans={m['answerable_count']}, unans={m['unanswerable_count']}) | "
            f"hit@1={_fmt_metric(m['hit@1'])} | hit@3={_fmt_metric(m['hit@3'])} | "
            f"unans_abstain={_fmt_metric(m['unanswerable_abstention_rate'])} | "
            f"cite={_fmt_metric(m['citation_presence_rate'])} | "
            f"num_ground={_fmt_metric(m['numeric_grounding_rate'])} | "
            f"reliable={_fmt_metric(m['reliability_pass_rate'])}"
        )


def _load_chunk_map() -> dict[int, dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, content, metadata FROM public.chunks"
        ).fetchall()
    return {
        int(r[0]): {"chunk_id": int(r[0]), "content": r[1], "metadata": r[2] or {}}
        for r in rows
    }


def _finalize_and_save(
    records: list[dict[str, Any]],
    results_dir: Path,
    *,
    top_k: int,
    configured_llm: str,
    configured_emb: str,
    configured_dim: int,
) -> Path:
    overall = _compute_group_metrics(records)
    by_language = _group_by(records, "language")
    by_register = _group_by(records, "register")
    by_topic = _group_by(records, "topic")

    now_utc = datetime.now(timezone.utc)
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / f"eval_{now_utc.strftime('%Y%m%d_%H%M%S')}.json"
    models_used = dict(Counter(r.get("model_used") or "none" for r in records))

    payload = {
        "timestamp_utc": now_utc.isoformat(),
        "llm_model": configured_llm,
        "models_used": models_used,
        "embedding_model": configured_emb,
        "embedding_dim": configured_dim,
        "top_k": top_k,
        "total_questions": overall["total_questions"],
        "hit@1": overall["hit@1"],
        "hit@3": overall["hit@3"],
        "unanswerable_abstention_rate": overall["unanswerable_abstention_rate"],
        "answerable_abstention_rate": overall["answerable_abstention_rate"],
        "citation_presence_rate": overall["citation_presence_rate"],
        "numeric_grounding_rate": overall["numeric_grounding_rate"],
        "avg_fact_coverage": overall["avg_fact_coverage"],
        "hallucination_rate": overall["hallucination_rate"],
        "reliability_pass_rate": overall["reliability_pass_rate"],
        "breakdown": {
            "by_language": by_language,
            "by_register": by_register,
            "by_topic": by_topic,
        },
        "results": records,
    }

    out_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("Evaluation Summary:")
    print(f"  timestamp_utc: {payload['timestamp_utc']}")
    print(f"  llm_model (configured): {configured_llm}")
    print(f"  models_used: {models_used}")
    print(f"  embedding_model: {configured_emb}")
    print(f"  embedding_dim: {configured_dim}")
    print(f"  top_k: {top_k}")
    print(f"  total_questions: {overall['total_questions']}")
    print(f"  hit@1: {overall['hit@1']}")
    print(f"  hit@3: {overall['hit@3']}")
    print(f"  unanswerable_abstention_rate: {overall['unanswerable_abstention_rate']}")
    print(f"  answerable_abstention_rate: {overall['answerable_abstention_rate']}")
    print(f"  citation_presence_rate: {overall['citation_presence_rate']}")
    print(f"  numeric_grounding_rate: {overall['numeric_grounding_rate']}")
    print(f"  avg_fact_coverage: {overall['avg_fact_coverage']}")
    print(f"  hallucination_rate: {overall['hallucination_rate']}")
    print(f"  reliability_pass_rate: {overall['reliability_pass_rate']}")

    _print_breakdown_table("language", by_language)
    _print_breakdown_table("register", by_register)
    _print_breakdown_table("topic", by_topic)
    print(f"\nSaved full run to: {out_file}")

    return out_file


def rescore_saved_results(results_path: Path, results_dir: Path) -> Path:
    saved = json.loads(results_path.read_text(encoding="utf-8"))
    chunk_map = _load_chunk_map()
    records: list[dict[str, Any]] = []

    for r in saved.get("results") or []:
        cites = r.get("citations") or []
        chunks = [
            chunk_map[c["chunk_id"]]
            for c in cites
            if c.get("chunk_id") in chunk_map
        ]
        rel = evaluate_record_reliability(
            question=r.get("question") or "",
            answer=r.get("answer") or "",
            answerable=bool(r.get("answerable")),
            abstained=bool(r.get("abstained")),
            hit_at_3=bool(r.get("hit@3")),
            citations=cites,
            retrieved_chunks=chunks,
            expected_facts=r.get("expected_facts") or "",
        )
        records.append({**r, **rel})

    return _finalize_and_save(
        records,
        results_dir,
        top_k=int(saved.get("top_k") or 3),
        configured_llm=str(saved.get("llm_model") or settings.llm_model),
        configured_emb=str(saved.get("embedding_model") or settings.embedding_model),
        configured_dim=int(saved.get("embedding_dim") or settings.embedding_dim),
    )


def run_evaluation(
    csv_path: Path,
    results_dir: Path,
    *,
    top_k: int = 3,
    limit: int | None = None,
    llm_model: str | None = None,
    embedding_model: str | None = None,
    embedding_dim: int | None = None,
) -> Path:
    configured_llm = llm_model or settings.llm_model
    configured_emb = embedding_model or settings.embedding_model
    configured_dim = (
        embedding_dim if embedding_dim is not None else settings.embedding_dim
    )
    records: list[dict[str, Any]] = []

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        if limit is not None:
            rows = rows[:limit]

        for row in rows:
            q_id = (row.get("id") or "").strip()
            language = (row.get("language") or "unknown").strip()
            register = (row.get("register") or "unknown").strip()
            topic = (row.get("topic") or "unknown").strip()
            question = (row.get("question") or "").strip()
            if not question:
                print(f"Skipping row id={q_id or '<missing>'}: empty question")
                continue

            expected_heading = (row.get("expected_heading") or "").strip()
            answerable = _parse_bool(row.get("answerable"))
            expected_facts = (row.get("expected_facts") or "").strip()

            try:
                out = generate_answer(question=question, top_k=top_k)
            except RuntimeError as exc:
                print(f"{q_id}: generation failed ({exc}); saving partial results")
                break

            retrieved_chunks = out.get("retrieved_chunks") or []
            abstained = bool(out.get("abstained"))
            citations = out.get("citations") or []
            answer_text = out.get("answer") or ""

            hit1 = (
                _heading_matches(expected_heading, retrieved_chunks, 1)
                if answerable
                else False
            )
            hit3 = (
                _heading_matches(expected_heading, retrieved_chunks, top_k)
                if answerable
                else False
            )

            rel = evaluate_record_reliability(
                question=question,
                answer=answer_text,
                answerable=answerable,
                abstained=abstained,
                hit_at_3=hit3,
                citations=citations,
                retrieved_chunks=retrieved_chunks,
                expected_facts=expected_facts,
            )

            top_chunk = retrieved_chunks[0] if retrieved_chunks else {}
            records.append(
                {
                    "id": q_id,
                    "language": language,
                    "register": register,
                    "topic": topic,
                    "question": question,
                    "expected_heading": expected_heading,
                    "answerable": answerable,
                    "expected_facts": expected_facts,
                    "hit@1": hit1,
                    "hit@3": hit3,
                    "abstained": abstained,
                    "model_used": out.get("model_used"),
                    "answer": answer_text,
                    "citations": citations,
                    "top1_chunk_id": top_chunk.get("chunk_id"),
                    "top1_heading": (top_chunk.get("metadata") or {}).get("heading"),
                    "top1_doc_type": top_chunk.get("doc_type"),
                    "top1_similarity": round(float(top_chunk["similarity"]), 4)
                    if "similarity" in top_chunk
                    else None,
                    **rel,
                }
            )

    return _finalize_and_save(
        records,
        results_dir,
        top_k=top_k,
        configured_llm=configured_llm,
        configured_emb=configured_emb,
        configured_dim=configured_dim,
    )


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Evaluate SupportIQ RAG retrieval & reliability."
    )
    parser.add_argument(
        "--from-results",
        type=Path,
        default=None,
        help="Re-score an existing eval JSON file offline using Neon chunk contents.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of questions to evaluate from the CSV.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="Number of top chunks to retrieve per question.",
    )
    args = parser.parse_args()
    results_dir = project_root / "eval" / "results"
    if args.from_results:
        rescore_saved_results(args.from_results, results_dir)
    else:
        run_evaluation(
            csv_path=project_root / "eval" / "test_questions.csv",
            results_dir=results_dir,
            top_k=args.top_k,
            limit=args.limit,
        )
