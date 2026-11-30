from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.answer import generate_answer

SAMPLE_QUESTIONS = [
    "Comment augmenter le plafond de mon compte Orange Money à 100 000 DH ?",
    "كيفاش نقدر نتوصل بلفلوس مرسولين ليا من الخارج مباشرة فحساب Orange Money ديالي؟",
    "ila bghit ntl3 l plafond l 4000 DH f Orange Money, achmn wraq khassni n3ti?",
    "Est-ce que je peux demander un crédit immobilier via Orange Money ?",
]

if __name__ == "__main__":
    for q in SAMPLE_QUESTIONS:
        out = generate_answer(q, top_k=3)
        print("=" * 70)
        print("Q:", q)
        print("Top chunks:", [(c["metadata"].get("heading"), round(c["similarity"], 3)) for c in out["retrieved_chunks"]])
        print("A:\n", out["answer"])