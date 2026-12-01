from __future__ import annotations

import re
import time
from typing import Any

from app.config import settings
from app.retrieve import retrieve_chunks
from google import genai
from google.genai import types
from google.genai.errors import APIError

MODEL_CANDIDATES: list[str] = [
    settings.llm_model,
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
]

_CLIENT: genai.Client | None = None
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}

ABSTENTION_MARKERS: tuple[str, ...] = (
    # Français
    "ne contient pas",
    "ne contient aucune information",
    "ne contiennent pas",
    "ne contiennent aucune information",
    "pas mentionné",
    "pas mentionnée",
    "pas précisé",
    "pas précisée",
    "n'est pas disponible",
    "pas disponible",
    "information non disponible",
    "je ne peux pas répondre",
    # Darija / Arabe
    "ماكايناش",
    "ماكاينش",
    "ماشي مذكور",
    "غير متوفرة",
    "غير متوفر",
    "معلومة غير متوفرة",
    "لا تتوفر",
    "لا تتضمن أي معلومات",
    "لا توجد معلومات",
    "ما كاتذكرش",
    "ما فيهاش",
    "ما متوفرش",
    "ما متوفراش",
    # Arabizi
    "ma mtofrach",
    "mamtofrach",
    "ma mtofrch",
    "mamtofrch",
    "mafachra",
    "ma kaynach",
    "makaynach",
    "ma kaynch",
    "makaynch",
    "ma mdkourach",
    "machi mdkour",
    "ma3ndich",
)

SYSTEM_PROMPT = """Tu es un assistant support client ancré strictement dans les extraits documentaires fournis.

Règles impératives :
1. Réponds dans la langue et le registre de l'utilisateur (français, darija en alphabet arabe, ou arabizi) de manière claire, concise et utile.
2. N'invente jamais de règle, plafond, tarif ou procédure absent des extraits fournis.
3. Si l'information demandée est absente des extraits fournis, abstiens-toi clairement et indique que l'information n'est pas disponible dans la documentation fournie.
4. Si un calcul est nécessaire (par exemple un pourcentage ou un plafond maximum par opération), applique rigoureusement les règles et plafonds indiqués dans les extraits.
5. Si deux extraits présentent des informations contradictoires ou des versions/dates différentes, privilégie la source la plus récente (selon captured_at / doc_version) ou la plus spécifique au type de document, et signale brièvement la différence si pertinent.
6. Cite systématiquement les sources utilisées (titre du document, section/article et type/version si utile).
"""


def _dedupe_models(models: list[str]) -> list[str]:
    seen: list[str] = []
    for m in models:
        if m and m not in seen:
            seen.append(m)
    return seen


def _format_context(chunks: list[dict[str, Any]]) -> str:
    if not chunks:
        return "Aucun extrait pertinent trouvé."

    blocks: list[str] = []
    for i, ch in enumerate(chunks, start=1):
        meta = ch.get("metadata") or {}
        heading = meta.get("heading") or "Section sans titre"
        article_label = meta.get("article_label")
        doc_type = ch.get("doc_type") or meta.get("doc_type") or "unknown"
        doc_version = ch.get("doc_version") or meta.get("doc_version") or "unknown"
        captured_at = ch.get("captured_at") or meta.get("captured_at") or "unknown"
        source_title = ch.get("source_title") or ch.get("source_key") or "Source"
        source_url = ch.get("source_url") or "N/A"
        sim = ch.get("similarity", 0.0)

        header_lines = [
            f"[Extrait #{i} | chunk_id={ch.get('chunk_id')}]",
            f"Document: {source_title} (type={doc_type}, version={doc_version}, capturé_le={captured_at})",
            f"Section: {heading}" + (f" (article={article_label})" if article_label else ""),
            f"URL: {source_url} | Similarité: {sim:.4f}",
            "Contenu:",
            ch.get("content", ""),
        ]
        blocks.append("\n".join(header_lines))

    return "\n\n---\n\n".join(blocks)


def _looks_like_abstention(answer_text: str) -> bool:
    lowered = answer_text.lower()
    if any(marker in lowered for marker in ABSTENTION_MARKERS):
        return True
    if re.search(r"\bnon disponible\b", lowered):
        return True
    if re.search(r"\bma\s*mt[ou]u?f(?:e|a)?r[ae]?ch\b", lowered):
        return True
    return False


def _get_client() -> genai.Client:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = genai.Client(api_key=settings.gemini_api_key)
    return _CLIENT


def _is_daily_quota_error(exc: APIError) -> bool:
    msg = str(exc)
    return (
        "PerDay" in msg
        or "per day" in msg.lower()
        or "GenerateRequestsPerDay" in msg
    )


def _generate_with_fallback(client: genai.Client, prompt: str) -> tuple[str, str]:
    last_err: Exception | None = None
    now = time.monotonic()
    candidates = [
        m for m in _dedupe_models(MODEL_CANDIDATES)
        if _MODEL_COOLDOWN_UNTIL.get(m, 0.0) <= now
    ]
    if not candidates:
        candidates = _dedupe_models(MODEL_CANDIDATES)

    for model_name in candidates:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.1,
                    ),
                )
                text = (resp.text or "").strip()
                if text:
                    return text, model_name
            except APIError as exc:
                last_err = exc
                code = getattr(exc, "code", None)
                if code == 404:
                    # Permanently unavailable model: skip for the rest of this process.
                    _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + 86400.0
                    break
                if code == 429 and _is_daily_quota_error(exc):
                    # Daily quota exhausted: retrying in milliseconds cannot help; cool down and fall back.
                    _MODEL_COOLDOWN_UNTIL[model_name] = time.monotonic() + 3600.0
                    break
                if code in (429, 500, 503):
                    time.sleep(0.5 * (attempt + 1))
                    continue
                break
            except Exception as exc:
                last_err = exc
                break

    raise RuntimeError(f"Échec de génération sur tous les modèles candidats : {last_err}")


def generate_answer(
    question: str,
    *,
    top_k: int = 3,
    min_similarity: float = 0.0,
    doc_type: str | None = None,
    doc_version: str | None = None,
) -> dict[str, Any]:
    chunks = retrieve_chunks(
        question,
        top_k=top_k,
        doc_type=doc_type,
        doc_version=doc_version,
    )

    filtered_chunks = [ch for ch in chunks if float(ch.get("similarity", 0.0)) >= min_similarity]

    citations = [
        {
            "chunk_id": ch["chunk_id"],
            "document_id": ch["document_id"],
            "source_key": ch["source_key"],
            "source_title": ch["source_title"],
            "source_url": ch["source_url"],
            "doc_type": ch["doc_type"],
            "doc_version": ch["doc_version"],
            "captured_at": ch["captured_at"],
            "heading": (ch.get("metadata") or {}).get("heading"),
            "article_label": (ch.get("metadata") or {}).get("article_label"),
            "similarity": round(float(ch["similarity"]), 4),
        }
        for ch in filtered_chunks
    ]

    if not filtered_chunks:
        return {
            "question": question,
            "answer": "L'information demandée n'est pas disponible dans la documentation fournie.",
            "abstained": True,
            "model_used": None,
            "citations": [],
            "retrieved_chunks": [],
        }

    context_str = _format_context(filtered_chunks)
    prompt = f"""Question utilisateur :
{question}

Extraits documentaires disponibles :
{context_str}

Réponds uniquement à partir des extraits ci-dessus en respectant les règles système."""

    client = _get_client()
    answer_text, model_used = _generate_with_fallback(client, prompt)
    abstained = _looks_like_abstention(answer_text)

    return {
        "question": question,
        "answer": answer_text,
        "abstained": abstained,
        "model_used": model_used,
        "citations": citations,
        "retrieved_chunks": filtered_chunks,
    }