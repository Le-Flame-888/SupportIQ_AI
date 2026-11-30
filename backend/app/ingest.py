import json
from pathlib import Path
import re
from google import genai
from google.genai import types
from app.config import ROOT_DIR, settings
from app.db import get_connection

client = genai.Client(api_key=settings.gemini_api_key)


def chunk_markdown_by_heading(markdown_text: str) -> list[dict]:
    """Splits a Markdown FAQ document by '##' sections so each Q&A stays intact."""
    sections = re.split(r"(?m)^##\s+", markdown_text.strip())
    chunks = []

    for idx, section in enumerate(sections[1:]):  # skip document H1 header block
        lines = section.strip().splitlines()
        heading = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        full_chunk = f"## {heading}\n\n{body}"

        chunks.append(
            {
                "chunk_index": idx,
                "heading": heading,
                "content": full_chunk,
            }
        )
    return chunks


def embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Generates normalized 768-d embeddings using the Gemini API."""
    response = client.models.embed_content(
        model=settings.embedding_model,
        contents=texts,
        config=types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=settings.embedding_dim,
        ),
    )
    return [emb.values for emb in response.embeddings]


def ingest_markdown_file(
    file_path: Path,
    source_title: str,
    source_url: str,
    language: str = "fr",
) -> int:
    text = file_path.read_text(encoding="utf-8")
    chunks = chunk_markdown_by_heading(text)
    if not chunks:
        raise ValueError(f"No '##' sections found in {file_path}")

    embeddings = embed_texts([c["content"] for c in chunks], task_type="RETRIEVAL_DOCUMENT")

    with get_connection() as conn:
        # Remove previous version of the same source URL to keep ingestion idempotent
        conn.execute("DELETE FROM documents WHERE source_url = %s", (source_url,))

        doc_id = conn.execute(
            """
            INSERT INTO documents (source_title, source_url, language)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (source_title, source_url, language),
        ).fetchone()[0]

        for chunk, embedding in zip(chunks, embeddings):
            conn.execute(
                """
                INSERT INTO chunks (document_id, chunk_index, content, metadata, embedding)
                VALUES (%s, %s, %s, %s::jsonb, %s)
                """,
                (
                    doc_id,
                    chunk["chunk_index"],
                    chunk["content"],
                    json.dumps({"heading": chunk["heading"], "source_url": source_url}),
                    embedding,
                ),
            )
        conn.commit()

    return len(chunks)


if __name__ == "__main__":
    faq_path = ROOT_DIR / "data" / "raw" / "orange_money_faq.md"
    count = ingest_markdown_file(
        file_path=faq_path,
        source_title="Orange Maroc - Assistance Orange Money",
        source_url="https://www.orange.ma/orangemoney/Les-ressources-pratiques/Besoin-d-aide",
        language="fr",
    )
    print(f"Successfully ingested {count} FAQ chunks into Neon.")