from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

from app.config import settings
from app.operators import INWI_FAQ_KEY, INWI_FAQ_URL, Operator, validate_operator
from app.db import get_connection
from google import genai
from google.genai import types

DRAFT_MARKER = "[A VERIFIER - SOURCE OFFICIELLE]"
IngestionScope = Operator | Literal["all"]


class DraftError(ValueError):
    pass


def _check_draft(path: Path, text: str, doc_version: str) -> None:
    if DRAFT_MARKER in text:
        raise DraftError(f"Unresolved {DRAFT_MARKER} in {path}. Live ingestion blocked.")
    if "draft" in doc_version.lower():
        raise DraftError(f"Draft version {doc_version} in {path}. Live ingestion blocked.")


def _check_inwi_faq(operator, key, url, text):
    if operator == "inwi" and key == INWI_FAQ_KEY:
        preamble = text.partition("\n## ")[0].splitlines()
        if url != INWI_FAQ_URL or f"Source: {INWI_FAQ_URL}" not in preamble:
            raise ValueError(f"Inwi FAQ registry and Markdown must reference {INWI_FAQ_URL}")


ARTICLE_PATTERN = re.compile(
    r"(?im)^(?:#+\s*)?ARTICLE\s+([0-9IVXLCDM]+(?:\s*[-–—:]\s*[^\n]+)?)\s*$"
)
METADATA_LINE_PATTERN = re.compile(
    r"(?i)^(?:source|version|date(?:\s+(?:copied|de\s+capture(?:\s*/\s*effet)?))?)\s*:"
)
REQUIRED_SOURCE_COLUMNS = (
    "source_key",
    "title",
    "source_url",
    "raw_path",
    "doc_type",
    "doc_version",
    "captured_at",
    "chunk_strategy",
)
SUPPORTED_CHUNK_STRATEGIES = {"headings", "articles"}


@dataclass(frozen=True)
class ValidatedSource:
    source_key: str
    title: str
    source_url: str
    raw_path: Path
    doc_type: str
    doc_version: str
    captured_at: str
    chunk_strategy: str
    chunk_count: int
    operator: Operator = "orange"


def validate_sources_csv(
    csv_path: Path, base_dir: Path | None = None, *,
    operator: IngestionScope = "all", allow_drafts: bool = True,
) -> list[ValidatedSource]:
    if operator != "all":
        validate_operator(operator)
    if not csv_path.is_file():
        raise FileNotFoundError(f"Source registry not found: {csv_path}")

    resolved_base = base_dir or csv_path.parent
    validated: list[ValidatedSource] = []
    seen_keys: set[tuple[str, str]] = set()

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"Source registry has no header: {csv_path}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"Source registry has duplicate column names: {csv_path}")

        missing_columns = sorted(set(REQUIRED_SOURCE_COLUMNS) - set(reader.fieldnames))
        if missing_columns:
            raise ValueError(
                f"Source registry is missing required columns: {', '.join(missing_columns)}"
            )

        for line_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(f"Unexpected extra columns on registry line {line_number}")

            source_operator = validate_operator((row.get("operator") or "").strip() or "orange")
            if operator != "all" and source_operator != operator:
                continue

            values = {
                column: str(row.get(column) or "").strip()
                for column in REQUIRED_SOURCE_COLUMNS
            }
            missing_values = [
                column for column, value in values.items() if not value
            ]
            if missing_values:
                raise ValueError(
                    f"Missing values on registry line {line_number}: "
                    f"{', '.join(missing_values)}"
                )

            source_key = values["source_key"]
            if (source_operator, source_key) in seen_keys:
                raise ValueError(
                    f"Duplicate source_key '{source_key}' on registry line {line_number}"
                )
            seen_keys.add((source_operator, source_key))

            parsed_url = urlparse(values["source_url"])
            if parsed_url.scheme != "https" or not parsed_url.netloc:
                raise ValueError(
                    f"Invalid HTTPS source_url on registry line {line_number}"
                )

            try:
                captured_at = date.fromisoformat(values["captured_at"]).isoformat()
            except ValueError as exc:
                raise ValueError(
                    f"Invalid captured_at date on registry line {line_number}: "
                    f"{values['captured_at']}"
                ) from exc

            chunk_strategy = values["chunk_strategy"]
            if chunk_strategy not in SUPPORTED_CHUNK_STRATEGIES:
                supported = ", ".join(sorted(SUPPORTED_CHUNK_STRATEGIES))
                raise ValueError(
                    f"Unsupported chunk_strategy on registry line {line_number}: "
                    f"{chunk_strategy} (expected one of: {supported})"
                )

            configured_path = Path(values["raw_path"])
            if configured_path.is_absolute():
                raw_path = configured_path
            else:
                raw_path = resolved_base / configured_path
                if not raw_path.exists() and (csv_path.parent / configured_path).exists():
                    raw_path = csv_path.parent / configured_path
            raw_path = raw_path.resolve()
            if not raw_path.is_file():
                raise FileNotFoundError(
                    f"Raw source file from registry line {line_number} not found: {raw_path}"
                )

            content = raw_path.read_text(encoding="utf-8").strip()
            _check_inwi_faq(source_operator, source_key, values["source_url"], content)
            if not allow_drafts:
                _check_draft(raw_path, content, values["doc_version"])
            if not content:
                raise ValueError(f"Raw source file is empty: {raw_path}")
            sections = split_document(content, strategy=chunk_strategy)
            if not sections or any(not section.get("content", "").strip() for section in sections):
                raise ValueError(f"Raw source produced empty chunks: {raw_path}")

            validated.append(
                ValidatedSource(
                    source_key=source_key,
                    operator=source_operator,
                    title=values["title"],
                    source_url=values["source_url"],
                    raw_path=raw_path,
                    doc_type=values["doc_type"],
                    doc_version=values["doc_version"],
                    captured_at=captured_at,
                    chunk_strategy=chunk_strategy,
                    chunk_count=len(sections),
                )
            )

    if not validated:
        raise ValueError(f"Source registry contains no source rows for {operator}: {csv_path}")
    return validated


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
    operator: Operator = "orange",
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
    validate_operator(operator)
    model_name = embedding_model or settings.embedding_model
    dim = embedding_dim or settings.embedding_dim
    capture_date = date.fromisoformat(captured_at) if captured_at else date.today()

    raw_text = raw_path.read_text(encoding="utf-8")
    _check_inwi_faq(operator, source_key, source_url, raw_text)
    _check_draft(raw_path, raw_text, doc_version)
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
                operator, source_key, source_title, source_url, language,
                doc_type, doc_version, captured_at, metadata
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
            ON CONFLICT (operator, source_key) DO UPDATE SET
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
                operator,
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
            WHERE document_id = %s AND operator = %s
              AND embedding_model = %s
              AND embedding_dim = %s
            """,
            (doc_id, operator, model_name, dim),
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
                    operator, document_id, chunk_index, content, embedding,
                    embedding_model, embedding_dim, metadata
                )
                VALUES (%s, %s, %s, %s, %s::vector, %s, %s, %s::jsonb)
                """,
                (
                    operator,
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
        "operator": operator,
        "document_id": doc_id,
        "source_key": source_key,
        "doc_type": doc_type,
        "doc_version": doc_version,
        "captured_at": capture_date.isoformat(),
        "chunks_ingested": len(sections),
    }


def ingest_from_sources_csv(
    csv_path: Path, base_dir: Path | None = None, *, operator: IngestionScope = "all",
) -> list[dict[str, Any]]:
    # Finish preflight for the entire scope before embedding or replacing any chunks.
    sources = validate_sources_csv(csv_path, base_dir, operator=operator, allow_drafts=False)
    results: list[dict[str, Any]] = []
    for source in sources:
        res = upsert_document_and_chunks(
            source_key=source.source_key,
            operator=source.operator,
            title=source.title,
            source_url=source.source_url,
            raw_path=source.raw_path,
            doc_type=source.doc_type,
            doc_version=source.doc_version,
            captured_at=source.captured_at,
            chunk_strategy=source.chunk_strategy,
        )
        results.append(res)
    return results


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Ingest registered mobile money sources.")
    parser.add_argument("--operator", choices=("orange", "inwi", "iam", "all"), default="all",
                        help="Target only this operator (default: all).")
    parser.add_argument("--allow-drafts", action="store_true",
                        help="Allow unresolved placeholders only with --validate-only.")
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate source metadata and chunking without calling external APIs.",
    )
    args = parser.parse_args(argv)
    if args.allow_drafts and not args.validate_only:
        parser.error("--allow-drafts requires --validate-only")
    project_root = Path(__file__).resolve().parents[2]
    csv_path = project_root / "data" / "sources.csv"
    base_dir = project_root / "data"
    try:
        if not args.validate_only:
            summary = ingest_from_sources_csv(csv_path, base_dir, operator=args.operator)
        else:
            sources = validate_sources_csv(
                csv_path, base_dir, operator=args.operator, allow_drafts=args.allow_drafts,
            )
            summary = [
                {
                    "operator": source.operator,
                    "source_key": source.source_key,
                    "title": source.title,
                    "raw_path": source.raw_path.relative_to(project_root).as_posix(),
                    "chunks": source.chunk_count,
                }
                for source in sources
            ]
    except DraftError as exc:
        parser.error(str(exc))
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
