from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.operators import Operator, validate_operator
from app.reliability import evaluate_record_reliability
from scripts.plot_results import generate_dashboard


QUESTION_FILES = {
    "orange": "test_questions.csv",
    "inwi": "test_questions_inwi.csv",
    "iam": "test_questions_iam.csv",
}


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


def _compute_group_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    answered = [r for r in answerable if not r["abstained"]]
    populations = {
        "hit@1": (answerable, "hit@1"),
        "hit@3": (answerable, "hit@3"),
        "unanswerable_abstention_rate": (unanswerable, "abstained"),
        "answerable_abstention_rate": (answerable, "abstained"),
        "citation_presence_rate": (answered, "citation_present"),
        "numeric_grounding_rate": (answered, "numeric_grounded"),
        "hallucination_rate": (rows, "hallucination_suspected"),
        "reliability_pass_rate": (rows, "reliable"),
    }
    counts = {
        name: {"numerator": sum(bool(r.get(key)) for r in population),
               "denominator": len(population)}
        for name, (population, key) in populations.items()
    }
    coverage = [float(r["fact_coverage"]) for r in answered if r.get("fact_coverage") is not None]
    counts["avg_fact_coverage"] = {
        "numerator": round(sum(coverage), 8),
        "denominator": len(coverage),
        "eligible_questions": len(answered),
    }
    return {
        "total_questions": len(rows),
        "answerable_count": len(answerable),
        "unanswerable_count": len(unanswerable),
        "metric_counts": counts,
        **{
            name: round(count["numerator"] / count["denominator"], 4)
            if count["denominator"] else None
            for name, count in counts.items()
        },
    }


def _group_by(
    records: list[dict[str, Any]], key: str
) -> dict[str, dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        buckets[str(rec.get(key) or "unknown")].append(rec)
    return {k: _compute_group_metrics(v) for k, v in sorted(buckets.items())}


def _fmt_metric(metrics: dict[str, Any], key: str) -> str:
    value = metrics[key]
    count = metrics["metric_counts"][key]
    rate = f"{value:.4f}" if value is not None else "n/a"
    return f"{rate} ({count['numerator']}/{count['denominator']})"


def _print_breakdown_table(
    title: str, breakdown: dict[str, dict[str, Any]]
) -> None:
    print(f"\nBreakdown by {title}:")
    for group_name, m in breakdown.items():
        print(
            f"  {group_name:<18} | n={m['total_questions']:<2} "
            f"(ans={m['answerable_count']}, unans={m['unanswerable_count']}) | "
            f"hit@1={_fmt_metric(m, 'hit@1')} | hit@3={_fmt_metric(m, 'hit@3')} | "
            f"unans_abstain={_fmt_metric(m, 'unanswerable_abstention_rate')} | "
            f"cite={_fmt_metric(m, 'citation_presence_rate')} | "
            f"num_ground={_fmt_metric(m, 'numeric_grounding_rate')} | "
            f"reliable={_fmt_metric(m, 'reliability_pass_rate')}"
        )


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _evidence_path(path: Path) -> Path:
    return path.with_suffix(".evidence.local.json")


def _chunk_ref(chunk: dict[str, Any]) -> dict[str, Any]:
    return {"chunk_id": chunk["chunk_id"], "content_sha256": _digest(chunk["content"])}


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def snapshot_legacy_results(path: Path) -> None:
    import psycopg
    from dotenv import dotenv_values

    env_path = BACKEND_DIR.parent / ".env"
    database_url = os.getenv("DATABASE_URL") or dotenv_values(env_path).get("DATABASE_URL")
    if not database_url:
        raise SystemExit("Neon evidence read requires DATABASE_URL in the local environment.")

    saved_bytes = path.read_bytes()
    saved = json.loads(saved_bytes)
    if saved.get("operator", "orange") != "orange":
        raise ValueError("Legacy snapshots are only supported for Orange.")
    if saved.get("evidence_origin"):
        raise ValueError("Legacy snapshot capture requires an original legacy results file.")
    ids = sorted({c["chunk_id"] for r in saved["results"] for c in r["citations"]})
    try:
        with psycopg.connect(database_url, connect_timeout=10) as conn:
            rows = conn.execute(
                "SELECT id, content, metadata FROM public.chunks WHERE id = ANY(%s) AND operator = 'orange'",
                (ids,),
            ).fetchall()
    except psycopg.Error:
        raise SystemExit("Neon evidence read failed. Connection details omitted.") from None

    chunks = {
        str(chunk_id): {"chunk_id": chunk_id, "content": content, "metadata": metadata or {}}
        for chunk_id, content, metadata in rows
    }
    missing = sorted(set(ids) - {int(key) for key in chunks})
    if missing:
        raise ValueError(f"Missing historical chunk IDs: {missing}")
    heading_mismatches = sorted({
        c["chunk_id"]
        for r in saved["results"]
        for c in r["citations"]
        if c.get("heading") != chunks[str(c["chunk_id"])]["metadata"].get("heading")
    })
    if heading_mismatches:
        raise ValueError(f"Historical chunk heading mismatches: {heading_mismatches}")

    snapshot = _evidence_path(path)
    _write_json(snapshot, {
        "origin": "reconstructed_from_neon",
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "results_sha256": sha256(saved_bytes).hexdigest(),
        "chunks": chunks,
    })
    print(f"Captured {len(chunks)}/{len(ids)} historical chunk IDs in {snapshot}")


def _finalize_and_save(
    records: list[dict[str, Any]],
    results_dir: Path,
    *,
    operator: Operator,
    top_k: int,
    configured_llm: str,
    configured_emb: str,
    configured_dim: int,
    provenance: dict[str, Any],
    evidence: dict[str, Any],
) -> Path:
    overall = _compute_group_metrics(records)
    by_language = _group_by(records, "language")
    by_register = _group_by(records, "register")
    by_topic = _group_by(records, "topic")

    now_utc = datetime.now(timezone.utc)
    results_dir = results_dir / validate_operator(operator)
    results_dir.mkdir(parents=True, exist_ok=True)
    out_file = results_dir / f"eval_{now_utc.strftime('%Y%m%d_%H%M%S_%f')}.json"
    models_used = dict(Counter(r.get("model_used") or "none" for r in records))

    payload = {
        "operator": operator,
        "timestamp_utc": now_utc.isoformat(),
        **provenance,
        "evidence_origin": evidence["origin"],
        "metric_counts": overall["metric_counts"],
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

    serialized = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    _write_json(_evidence_path(out_file), {
        **evidence, "operator": operator, "results_sha256": sha256(serialized).hexdigest()
    })
    with out_file.open("xb") as f:
        f.write(serialized)

    print("Evaluation Summary:")
    print(f"  timestamp_utc: {payload['timestamp_utc']}")
    print(f"  llm_model (configured): {configured_llm}")
    print(f"  models_used: {models_used}")
    print(f"  embedding_model: {configured_emb}")
    print(f"  embedding_dim: {configured_dim}")
    print(f"  top_k: {top_k}")
    print(f"  total_questions: {overall['total_questions']}")
    for metric in overall["metric_counts"]:
        print(f"  {metric}: {_fmt_metric(overall, metric)}")

    _print_breakdown_table("language", by_language)
    _print_breakdown_table("register", by_register)
    _print_breakdown_table("topic", by_topic)
    print(f"\nSaved results to: {out_file}")

    try:
        dashboard = generate_dashboard(results_dir)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Dashboard generation failed ({type(exc).__name__}); results are saved.")
    else:
        print(f"Saved dashboard to: {dashboard}")

    return out_file


def rescore_saved_results(
    results_path: Path, results_dir: Path, *, operator: Operator = "orange",
) -> Path:
    saved_bytes = results_path.read_bytes()
    saved = json.loads(saved_bytes)
    if saved.get("operator", "orange") != operator:
        raise ValueError("Saved results do not match the requested operator.")
    snapshot = _evidence_path(results_path)
    if not snapshot.is_file():
        raise SystemExit(f"Missing local evidence snapshot: {snapshot}")
    evidence = json.loads(snapshot.read_text(encoding="utf-8"))
    if evidence.get("operator", "orange") != operator:
        raise ValueError("Evidence does not match the requested operator.")
    if evidence["results_sha256"] != sha256(saved_bytes).hexdigest():
        raise ValueError("Evidence snapshot does not match the results file.")
    chunk_map = evidence["chunks"]
    legacy = "evidence_origin" not in saved
    records: list[dict[str, Any]] = []

    for r in saved["results"]:
        cites = r.get("citations") or []
        refs = cites if legacy else r["retrieved_chunk_refs"]
        chunks = [chunk_map[str(ref["chunk_id"])] for ref in refs]
        actual_refs = [_chunk_ref(chunk) for chunk in chunks]
        if not legacy and actual_refs != refs:
            raise ValueError(f"Evidence content hashes differ for {r['id']}.")
        rel = evaluate_record_reliability(
            question=r.get("question") or "",
            answer=r.get("answer") or "",
            answerable=bool(r.get("answerable")),
            abstained=bool(r.get("abstained")),
            hit_at_3=bool(r.get("hit@3")),
            citations=cites,
            retrieved_chunks=chunks,
            expected_facts=r.get("expected_facts") or "",
            structural_citations=saved.get("citation_mode") == "structural",
        )
        records.append({**r, "retrieved_chunk_refs": actual_refs, **rel})

    return _finalize_and_save(
        records,
        results_dir,
        operator=operator,
        top_k=int(saved.get("top_k") or 3),
        configured_llm=saved["llm_model"],
        configured_emb=saved["embedding_model"],
        configured_dim=saved["embedding_dim"],
        provenance={
            "rescored_from": results_path.name,
            "rescored_from_sha256": sha256(saved_bytes).hexdigest(),
            "prompt_sha256": saved.get("prompt_sha256"),
            "planned_questions": saved.get("planned_questions", saved["total_questions"]),
            "complete": saved.get("complete"),
            "citation_mode": saved.get("citation_mode", "legacy"),
        },
        evidence=evidence,
    )


def run_evaluation(
    csv_path: Path,
    results_dir: Path,
    *,
    operator: Operator = "orange",
    top_k: int = 3,
    limit: int | None = None,
) -> Path:
    from app.answer import SYSTEM_PROMPT, generate_answer
    from app.config import settings

    validate_operator(operator)
    if csv_path.name in QUESTION_FILES.values() and csv_path.name != QUESTION_FILES[operator]:
        raise ValueError("Question set does not match the requested operator.")
    records: list[dict[str, Any]] = []
    evidence_chunks: dict[str, Any] = {}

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
                out = generate_answer(
                    question=question, top_k=top_k, operator=operator, allow_fallback=False,
                )
            except RuntimeError as exc:
                print(f"{q_id}: generation failed ({exc}); saving partial results")
                break

            retrieved_chunks = out.get("retrieved_chunks") or []
            citations = out.get("citations") or []
            if any(item.get("operator") != operator for item in [*retrieved_chunks, *citations]):
                raise ValueError(f"{q_id}: evidence outside operator {operator}")
            for chunk in retrieved_chunks:
                key = str(chunk["chunk_id"])
                snapshot_chunk = {
                    field: chunk[field] for field in ("chunk_id", "content", "metadata")
                }
                if evidence_chunks.setdefault(key, snapshot_chunk) != snapshot_chunk:
                    raise ValueError(f"Chunk {key} changed during the run.")
            abstained = bool(out.get("abstained"))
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
                structural_citations=True,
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
                    "used_chunk_ids": out["used_chunk_ids"],
                    "invalid_chunk_ids": out["invalid_chunk_ids"],
                    "retrieved_chunk_refs": [_chunk_ref(chunk) for chunk in retrieved_chunks],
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
        operator=operator,
        top_k=top_k,
        configured_llm=settings.llm_model,
        configured_emb=settings.embedding_model,
        configured_dim=settings.embedding_dim,
        provenance={
            "prompt_sha256": _digest(SYSTEM_PROMPT),
            "planned_questions": len(rows),
            "complete": len(records) == len(rows),
            "citation_mode": "structural",
        },
        evidence={"origin": "recorded_at_generation", "chunks": evidence_chunks},
    )


def main(argv: list[str] | None = None) -> None:
    project_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Evaluate SupportIQ RAG retrieval & reliability."
    )
    parser.add_argument("--operator", choices=QUESTION_FILES, default="orange")
    parser.add_argument(
        "--from-results",
        type=Path,
        default=None,
        help="Re-score an existing eval JSON file using its local evidence snapshot.",
    )
    parser.add_argument(
        "--snapshot-legacy",
        type=Path,
        help="Read historical chunk IDs from Neon into a local evidence snapshot.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of questions to evaluate from the CSV.",
    )
    parser.add_argument(
        "--questions",
        type=Path,
        default=None,
        help="Custom CSV override. Defaults to the selected operator fixture.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=3,
        help="Number of top chunks to retrieve per question.",
    )
    args = parser.parse_args(argv)
    results_dir = project_root / "eval" / "results"
    if args.from_results and args.snapshot_legacy:
        parser.error("Choose either --from-results or --snapshot-legacy.")
    if args.questions and (args.from_results or args.snapshot_legacy):
        parser.error("--questions applies only to a new evaluation run.")
    if args.snapshot_legacy:
        if args.operator != "orange":
            parser.error("--snapshot-legacy only supports Orange.")
        snapshot_legacy_results(args.snapshot_legacy)
    elif args.from_results:
        rescore_saved_results(args.from_results, results_dir, operator=args.operator)
    else:
        if args.limit is not None and args.limit <= 0:
            parser.error("--limit must be positive.")
        run_evaluation(
            csv_path=args.questions or project_root / "eval" / QUESTION_FILES[args.operator],
            operator=args.operator,
            results_dir=results_dir,
            top_k=args.top_k,
            limit=args.limit,
        )


if __name__ == "__main__":
    main()
