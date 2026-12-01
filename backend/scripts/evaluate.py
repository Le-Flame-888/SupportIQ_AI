from __future__ import annotations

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

def _parse_bool(val: str | None) -> bool:
    return str(val or "").strip().lower() in {"1", "true", "yes", "y"}


def _heading_matches(expected_heading: str, retrieved_chunks: list[dict[str, Any]], k: int) -> bool:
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


def _compute_group_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    answerable_rows = [r for r in rows if r["answerable"]]
    unanswerable_rows = [r for r in rows if not r["answerable"]]

    hit_at_1 = (
        sum(1 for r in answerable_rows if r["hit@1"]) / len(answerable_rows)
        if answerable_rows
        else None
    )
    hit_at_3 = (
        sum(1 for r in answerable_rows if r["hit@3"]) / len(answerable_rows)
        if answerable_rows
        else None
    )
    unanswerable_abstention_rate = (
        sum(1 for r in unanswerable_rows if r["abstained"]) / len(unanswerable_rows)
        if unanswerable_rows
        else None
    )
    answerable_abstention_rate = (
        sum(1 for r in answerable_rows if r["abstained"]) / len(answerable_rows)
        if answerable_rows
        else None
    )

    return {
        "total_questions": len(rows),
        "answerable_count": len(answerable_rows),
        "unanswerable_count": len(unanswerable_rows),
        "hit@1": round(hit_at_1, 4) if hit_at_1 is not None else None,
        "hit@3": round(hit_at_3, 4) if hit_at_3 is not None else None,
        "unanswerable_abstention_rate": (
            round(unanswerable_abstention_rate, 4)
            if unanswerable_abstention_rate is not None
            else None
        ),
        "answerable_abstention_rate": (
            round(answerable_abstention_rate, 4)
            if answerable_abstention_rate is not None
            else None
        ),
    }


def _group_by(records: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        buckets[str(rec.get(key) or "unknown")].append(rec)
    return {k: _compute_group_metrics(v) for k, v in sorted(buckets.items())}


def _print_breakdown_table(title: str, breakdown: dict[str, dict[str, Any]]) -> None:
    print(f"\nBreakdown by {title}:")
    for group_name, m in breakdown.items():
        h1 = f"{m['hit@1']:.4f}" if m["hit@1"] is not None else "n/a"
        h3 = f"{m['hit@3']:.4f}" if m["hit@3"] is not None else "n/a"
        abs_unans = (
            f"{m['unanswerable_abstention_rate']:.4f}"
            if m["unanswerable_abstention_rate"] is not None
            else "n/a"
        )
        print(
            f"  {group_name:<18} | n={m['total_questions']:<2} "
            f"(ans={m['answerable_count']}, unans={m['unanswerable_count']}) | "
            f"hit@1={h1} | hit@3={h3} | unans_abstain={abs_unans}"
        )


def run_evaluation(
    csv_path: Path,
    results_dir: Path,
    *,
    top_k: int = 3,
    llm_model: str | None = None,
    embedding_model: str | None = None,
    embedding_dim: int | None = None,
) -> Path:
    configured_llm = llm_model or settings.llm_model
    configured_emb = embedding_model or settings.embedding_model
    configured_dim = embedding_dim if embedding_dim is not None else settings.embedding_dim
    records: list[dict[str, Any]] = []

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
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

            out = generate_answer(question=question, top_k=top_k)
            retrieved_chunks = out.get("retrieved_chunks") or []
            abstained = bool(out.get("abstained"))

            hit1 = _heading_matches(expected_heading, retrieved_chunks, 1) if answerable else False
            hit3 = _heading_matches(expected_heading, retrieved_chunks, top_k) if answerable else False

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
                    "answer": out.get("answer"),
                    "citations": out.get("citations"),
                    "top1_chunk_id": top_chunk.get("chunk_id"),
                    "top1_heading": (top_chunk.get("metadata") or {}).get("heading"),
                    "top1_doc_type": top_chunk.get("doc_type"),
                    "top1_similarity": round(float(top_chunk["similarity"]), 4)
                    if "similarity" in top_chunk
                    else None,
                }
            )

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
        "breakdown": {
            "by_language": by_language,
            "by_register": by_register,
            "by_topic": by_topic,
        },
        "results": records,
    }

    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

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

    _print_breakdown_table("language", by_language)
    _print_breakdown_table("register", by_register)
    _print_breakdown_table("topic", by_topic)
    print(f"\nSaved full run to: {out_file}")

    return out_file


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    run_evaluation(
        csv_path=project_root / "eval" / "test_questions.csv",
        results_dir=project_root / "eval" / "results",
    )