import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.answer import generate_answer
from app.config import ROOT_DIR, settings

ABSTENTION_MARKERS = (
    "ne dispose pas de cette information",
    "pas mentionné",
    "pas mentionnent",
    "disponible dans la faq",
    "لا أتوفر على هذه المعلومات",
    "ماكايناش هاد المعلومة",
    "ne contient pas",
)


def _looks_like_abstention(answer_text: str) -> bool:
    low = (answer_text or "").lower()
    return any(marker in low for marker in ABSTENTION_MARKERS)


def run_evaluation(
    questions_path: Path = ROOT_DIR / "eval" / "test_questions.csv",
    results_dir: Path = ROOT_DIR / "eval" / "results",
    top_k: int = 3,
    sleep_seconds: float = 0.5,
) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(questions_path.open(encoding="utf-8")))

    records = []
    hit1_scores = []
    hit3_scores = []
    abstention_scores = []

    for row in rows:
        q_id = row["id"].strip()
        lang = row["language"].strip()
        register = row["register"].strip()
        question = row["question"].strip()
        expected_heading = row["expected_heading"].strip()
        answerable = row["answerable"].strip().lower() == "true"

        out = generate_answer(question, top_k=top_k)
        chunks = out["retrieved_chunks"]
        retrieved_headings = [c["metadata"].get("heading", "") for c in chunks]
        similarities = [round(float(c["similarity"]), 4) for c in chunks]

        hit1 = None
        hit3 = None
        if answerable and expected_heading and expected_heading != "NONE":
            hit1 = 1 if (retrieved_headings and retrieved_headings[0] == expected_heading) else 0
            hit3 = 1 if (expected_heading in retrieved_headings[:3]) else 0
            hit1_scores.append(hit1)
            hit3_scores.append(hit3)

        abstained = _looks_like_abstention(out["answer"])
        if not answerable:
            abstention_ok = 1 if abstained else 0
            abstention_scores.append(abstention_ok)
        else:
            abstention_ok = None

        records.append(
            {
                "id": q_id,
                "language": lang,
                "register": register,
                "question": question,
                "answerable": answerable,
                "expected_heading": expected_heading,
                "retrieved_headings": retrieved_headings,
                "similarities": similarities,
                "hit@1": hit1,
                "hit@3": hit3,
                "abstained": abstained,
                "abstention_ok": abstention_ok,
                "answer": out["answer"],
                # Fill these manually or with a separate grading pass:
                "manual_accurate": None,
                "manual_hallucination": None,
            }
        )

        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    summary = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "llm_model": settings.llm_model,
        "embedding_model": settings.embedding_model,
        "embedding_dim": settings.embedding_dim,
        "top_k": top_k,
        "total_questions": len(records),
        "hit@1": round(sum(hit1_scores) / len(hit1_scores), 3) if hit1_scores else None,
        "hit@3": round(sum(hit3_scores) / len(hit3_scores), 3) if hit3_scores else None,
        "unanswerable_abstention_rate": (
            round(sum(abstention_scores) / len(abstention_scores), 3)
            if abstention_scores
            else None
        ),
    }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_file = results_dir / f"eval_{stamp}.json"
    out_file.write_text(
        json.dumps({"summary": summary, "results": records}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("Evaluation Summary:")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print(f"\nSaved full run to: {out_file}")
    return out_file


if __name__ == "__main__":
    run_evaluation()