from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from app.config import settings
from app.db import get_connection
from google import genai
from google.genai import types

ARTICLE_PATTERN = re.compile(
    r"(?im)^(?:#+\s*)?ARTICLE\s+([0-9IVXLCDM]+(?:\s*[-–—:]\s*[^\n]+)?)\s*$"
)
METADATA_LINE_PATTERN = re.compile(
    r"(?i)^(?:source|version|date(?:\s+(?:copied|de\s+capture(?:\s*/\s*effet)?))?)\s*:"
)


def _is_metadata_preamble(text: str) -> bool:
    """Retourne True si un préambule ne contient qu'un titre et des métadonnées."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return True
    return all(line.startswith("#") or bool(METADATA_LINE_PATTERN.match(line)) for line in lines)


def chunk_by_headings(markdown_text: str) -> list[dict[str, Any]]:
    """Découpe un document Markdown par sections '## '."""
    sections: list[dict[str, Any]] = []
    current_heading: str | None = None
    buffer: list[str] = []

    for line in markdown_text.splitlines():
        if line.startswith("## "):
            text = "\n".join(buffer).strip()
            if text and not (current_heading is None and _is_metadata_preamble(text)):
                sections.append({"heading": current_heading, "content": text})
            current_heading = line[3:].strip()
            buffer = [line]
        else:
            buffer.append(line)

    tail = "\n".join(buffer).strip()
    if tail and not (current_heading is None and sections and _is_metadata_preamble(tail)):
        sections.append({"heading": current_heading, "content": tail})

    return sections


def chunk_by_articles(text: str) -> list[dict[str, Any]]:
    """Découpe un document juridique ou contractuel par 'ARTICLE <n>'."""
    matches = list(ARTICLE_PATTERN.finditer(text))
    if not matches:
        return chunk_by_headings(text)

    chunks: list[dict[str, Any]] = []
    preamble = text[: matches[0].start()].strip()
    if preamble and not _is_metadata_preamble(preamble):
        chunks.append(
            {
                "heading": "Préambule",
                "article_label": "PREAMBULE",
                "content": preamble,
            }
        )

    for idx, match in enumerate(matches):
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        section_text = text[start:end].strip()
        label = match.group(1).strip()
        if section_text:
            chunks.append(
                {
                    "heading": f"ARTICLE {label}",
                    "article_label": label,
                    "content": section_text,
                }
            )

    return chunks


def split_document(text: str, strategy: str = "headings") -> list[dict[str, Any]]:
    if strategy == "articles":
        return chunk_by_articles(text)
    return chunk_by_headings(text)


def embed_texts(client: genai.Client, texts: list[str], model: str, dim: int) -> list[list[float]]:
    vectors: list[list[float]] = []
    for text in texts:
        resp = client.models.embed_content(
            model=model,
            contents=text,
            config=types.EmbedContentConfig(
                task_type="RETRIEVAL_DOCUMENT",
                output_dimensionality=dim,
            ),
        )
        values = list(resp.embeddings[0].values)
        if len(values) != dim:
            raise ValueError(f"Dimension attendue {dim}, reçue {len(values)} pour {model}")
        vectors.append(values)
    return vectors


def upsert_document_and_chunks(
    *,
    source_key: str,
    title: str,
    source_url: str | None,
    raw_path: Path,
    doc_type: str = "help_page",
    doc_version: str = "v1",
    captured_at: str | None = None,
    chunk_strategy: str = "headings",
    embedding_model: str | None = None,
    embedding_dim: int | None = None,
) -> dict[str, Any]:
    model_name = embedding_model or settings.embedding_model
    dim = embedding_dim or settings.embedding_dim
    capture_date = date.fromisoformat(captured_at) if captured_at else date.today()

    raw_text = raw_path.read_text(encoding="utf-8")
    sections = split_document(raw_text, strategy=chunk_strategy)
    if not sections:
        raise ValueError(f"Aucun chunk généré pour {raw_path}")

    client = genai.Client(api_key=settings.gemini_api_key)
    embeddings = embed_texts(
        client=client,
        texts=[s["content"] for s in sections],
        model=model_name,
        dim=dim,
    )

    doc_meta = {
        "chunk_strategy": chunk_strategy,
        "raw_file": str(raw_path.as_posix()),
        "chunk_count": len(sections),
    }

    with get_connection() as conn:
        doc_row = conn.execute(
            """
            INSERT INTO documents (
                source_key, source_title, source_url, language,
                doc_type, doc_version, captured_at, metadata
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (source_key) DO UPDATE SET
                source_title = EXCLUDED.source_title,
                source_url = EXCLUDED.source_url,
                language = COALESCE(EXCLUDED.language, documents.language),
                doc_type = EXCLUDED.doc_type,
                doc_version = EXCLUDED.doc_version,
                captured_at = EXCLUDED.captured_at,
                metadata = EXCLUDED.metadata
            RETURNING id
            """,
            (
                source_key,
                title,
                source_url,
                "fr",
                doc_type,
                doc_version,
                capture_date,
                json.dumps(doc_meta, ensure_ascii=False),
            ),
        ).fetchone()

        doc_id = doc_row[0] if doc_row else None
        if doc_id is None:
            raise RuntimeError(f"Échec de l'upsert du document pour source_key={source_key}")

        # Remplace proprement les chunks de ce document pour ce modèle/dimension
        conn.execute(
            """
            DELETE FROM chunks
            WHERE document_id = %s
              AND embedding_model = %s
              AND embedding_dim = %s
            """,
            (doc_id, model_name, dim),
        )

        for idx, (sec, vec) in enumerate(zip(sections, embeddings)):
            chunk_meta = {
                "heading": sec.get("heading"),
                "article_label": sec.get("article_label"),
                "doc_type": doc_type,
                "doc_version": doc_version,
                "captured_at": capture_date.isoformat(),
                "char_len": len(sec["content"]),
            }
            vec_literal = "[" + ",".join(f"{x:.8f}" for x in vec) + "]"
            conn.execute(
                """
                INSERT INTO chunks (
                    document_id, chunk_index, content, embedding,
                    embedding_model, embedding_dim, metadata
                )
                VALUES (%s, %s, %s, %s::vector, %s, %s, %s::jsonb)
                """,
                (
                    doc_id,
                    idx,
                    sec["content"],
                    vec_literal,
                    model_name,
                    dim,
                    json.dumps(chunk_meta, ensure_ascii=False),
                ),
            )

    return {
        "document_id": doc_id,
        "source_key": source_key,
        "doc_type": doc_type,
        "doc_version": doc_version,
        "captured_at": capture_date.isoformat(),
        "chunks_ingested": len(sections),
    }


def ingest_from_sources_csv(csv_path: Path, base_dir: Path | None = None) -> list[dict[str, Any]]:
    resolved_base = base_dir or csv_path.parent
    results: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_rel = row["raw_path"].strip()
            if Path(raw_rel).is_absolute():
                raw_path = Path(raw_rel)
            else:
                raw_path = resolved_base / raw_rel
                if not raw_path.exists() and (csv_path.parent / raw_rel).exists():
                    raw_path = csv_path.parent / raw_rel
            res = upsert_document_and_chunks(
                source_key=row["source_key"].strip(),
                title=row["title"].strip(),
                source_url=(row.get("source_url") or "").strip() or None,
                raw_path=raw_path,
                doc_type=(row.get("doc_type") or "help_page").strip(),
                doc_version=(row.get("doc_version") or "v1").strip(),
                captured_at=(row.get("captured_at") or "").strip() or None,
                chunk_strategy=(row.get("chunk_strategy") or "headings").strip(),
            )
            results.append(res)
    return results


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[2]
    summary = ingest_from_sources_csv(
        csv_path=project_root / "data" / "sources.csv",
        base_dir=project_root / "data",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))