from __future__ import annotations

import json
from typing import Any

from google import genai
from google.genai import types

from app.config import settings
from app.db import get_connection
from app.operators import (
    AUTO_MODES, VERIFIED_SOURCES, detect_operators, OperatorFilter, matches_official_source, validate_operator,
)


_CLIENT: genai.Client | None = None


def _get_client() -> genai.Client:
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = genai.Client(api_key=settings.gemini_api_key)
    return _CLIENT


def _normalize_metadata(raw_meta: Any) -> dict[str, Any]:
    if isinstance(raw_meta, dict):
        return dict(raw_meta)
    if isinstance(raw_meta, str) and raw_meta.strip():
        return json.loads(raw_meta)
    return {}


def embed_query(
    question: str,
    *,
    embedding_model: str | None = None,
    embedding_dim: int | None = None,
) -> list[float]:
    model_name = str(embedding_model or settings.embedding_model).strip()
    dim = int(embedding_dim if embedding_dim is not None else settings.embedding_dim)
    cleaned = (question or "").strip()
    if not cleaned:
        raise ValueError("Cannot embed an empty or whitespace-only query string.")

    client = _get_client()
    resp = client.models.embed_content(
        model=model_name,
        contents=cleaned,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=dim,
        ),
    )
    values = list(resp.embeddings[0].values)
    if len(values) != dim:
        raise ValueError(f"Dimension attendue {dim}, reçue {len(values)} pour {model_name}")
    return values


def retrieve_chunks(
    question: str,
    *,
    top_k: int = 3,
    operator: OperatorFilter = "orange",
    embedding_model: str | None = None,
    embedding_dim: int | None = None,
    doc_type: str | None = None,
    doc_version: str | None = None,
) -> list[dict[str, Any]]:
    detected = detect_operators(question) if operator in AUTO_MODES else ()
    if len(detected) == 1:
        operator = detected[0]
    filtered = operator not in AUTO_MODES
    if filtered:
        validate_operator(operator)
    model_name = str(embedding_model or settings.embedding_model).strip()
    dim = int(embedding_dim if embedding_dim is not None else settings.embedding_dim)
    safe_top_k = max(1, int(top_k))

    query_vec = embed_query(
        question,
        embedding_model=model_name,
        embedding_dim=dim,
    )
    vec_literal = "[" + ",".join(f"{x:.8f}" for x in query_vec) + "]"

    clauses = [
        "c.embedding_model = %(embedding_model)s::text",
        "c.embedding_dim = %(embedding_dim)s::int",
    ]
    params: dict[str, Any] = {
        "vec": vec_literal,
        "embedding_model": model_name,
        "embedding_dim": dim,
        "top_k": safe_top_k,
    }

<<<<<<< HEAD
    if filtered:
        clauses.append("c.operator = %(operator)s")
        params["operator"] = operator

    # Filter exact registry triples before ranking, including in unscoped Auto.
    sources = [(op, key, url) for op, key, url in VERIFIED_SOURCES
               if (not filtered or op == operator) and (not detected or op in detected)]
    clauses.append(
        "(d.operator, d.source_key, d.source_url) IN "
        "(SELECT * FROM unnest(%(ops)s::text[], %(keys)s::text[], %(urls)s::text[]))"
    )
    params.update(ops=[s[0] for s in sources], keys=[s[1] for s in sources],
                  urls=[s[2] for s in sources])

=======
>>>>>>> origin/main
    if doc_type:
        clauses.append("d.doc_type = %(doc_type)s::text")
        params["doc_type"] = str(doc_type).strip()

    if doc_version:
        clauses.append("d.doc_version = %(doc_version)s::text")
        params["doc_version"] = str(doc_version).strip()

    # Column order:
    #  0: chunk_id
    #  1: document_id
    #  2: chunk_index
    #  3: content
    #  4: embedding_model
    #  5: embedding_dim
    #  6: chunk_metadata
    #  7: source_key
    #  8: source_title
    #  9: source_url
    # 10: doc_type
    # 11: doc_version
    # 12: captured_at
    # 13: doc_metadata
    # 14: similarity, 15: operator
<<<<<<< HEAD
    # Materialize scoped candidates so HNSW cannot rank other operators first.
    ranking = "ORDER BY c.embedding <=> %(vec)s::vector ASC LIMIT %(top_k)s"
    ranked = ""
    if len(detected) > 1:
        # Give each named operator its own top-k with a single query embedding.
        ranked = """, ranked AS (
            SELECT *, row_number() OVER (
                PARTITION BY operator ORDER BY embedding <=> %(vec)s::vector
            ) AS position
            FROM candidates
        )"""
        ranking = "WHERE position <= %(top_k)s ORDER BY operator, position"
    table = "ranked" if ranked else "candidates"
    sql = f"""
        WITH candidates AS MATERIALIZED (
            SELECT c.*, d.source_key, d.source_title, d.source_url, d.doc_type,
                   d.doc_version, d.captured_at, d.metadata AS doc_metadata
            FROM chunks c
            JOIN documents d ON d.id = c.document_id AND d.operator = c.operator
            WHERE {" AND ".join(clauses)}
        ){ranked}
        SELECT
            id AS chunk_id, document_id, chunk_index, content, embedding_model,
            embedding_dim, metadata, source_key, source_title, source_url, doc_type,
            doc_version, captured_at, doc_metadata,
            1 - (c.embedding <=> %(vec)s::vector) AS similarity, operator
        FROM {table} c
        {ranking}
    """

    results: list[dict[str, Any]] = []
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
        for row in rows:
            if detected and row[15] not in detected:
                continue
            if not matches_official_source(operator, row[15], row[7], row[9]):
                continue
            chunk_id = row[0]
            document_id = row[1]
            chunk_index = row[2]
            content = row[3]
            row_emb_model = row[4]
            row_emb_dim = row[5]
            c_meta = _normalize_metadata(row[6])
            source_key = row[7]
            source_title = row[8]
            source_url = row[9]
            row_doc_type = row[10]
            row_doc_version = row[11]
            captured_raw = row[12]
            d_meta = _normalize_metadata(row[13])
            similarity = float(row[14])
=======
    # Materialize operator-scoped candidates so HNSW cannot rank other operators first.
    scopes = [operator] if filtered else (
        ["orange", "inwi", "iam"] if operator == "all" else [None]
    )
    results: list[dict[str, Any]] = []
    with get_connection() as conn:
        rows = []
        for scope in scopes:
            scope_clauses = list(clauses)
            scope_params = dict(params)
            if scope:
                scope_clauses.append("c.operator = %(operator)s")
                scope_params["operator"] = scope
            materialization = "MATERIALIZED" if scope else ""
            sql = f"""
                WITH candidates AS {materialization} (
                    SELECT c.*, d.source_key, d.source_title, d.source_url, d.doc_type,
                           d.doc_version, d.captured_at, d.metadata AS doc_metadata
                    FROM chunks c
                    JOIN documents d ON d.id = c.document_id AND d.operator = c.operator
                    WHERE {" AND ".join(scope_clauses)}
                )
                SELECT
                    id AS chunk_id, document_id, chunk_index, content, embedding_model,
                    embedding_dim, metadata, source_key, source_title, source_url, doc_type,
                    doc_version, captured_at, doc_metadata,
                    1 - (c.embedding <=> %(vec)s::vector) AS similarity, operator
                FROM candidates c
                ORDER BY c.embedding <=> %(vec)s::vector ASC
                LIMIT %(top_k)s
            """
            rows.extend(conn.execute(sql, scope_params).fetchall())
>>>>>>> origin/main

    if operator == "all":
        ranked_rows = sorted(rows, key=lambda row: float(row[14]), reverse=True)
        best_by_operator = {}
        for row in ranked_rows:
            best_by_operator.setdefault(row[15], row)
        balanced = sorted(best_by_operator.values(), key=lambda row: float(row[14]), reverse=True)
        selected = balanced[:safe_top_k]
        selected_ids = {row[0] for row in selected}
        rows = selected + [
            row for row in ranked_rows if row[0] not in selected_ids
        ][:max(0, safe_top_k - len(selected))]

    for row in rows:
        chunk_id = row[0]
        document_id = row[1]
        chunk_index = row[2]
        content = row[3]
        row_emb_model = row[4]
        row_emb_dim = row[5]
        c_meta = _normalize_metadata(row[6])
        source_key = row[7]
        source_title = row[8]
        source_url = row[9]
        row_doc_type = row[10]
        row_doc_version = row[11]
        captured_raw = row[12]
        d_meta = _normalize_metadata(row[13])
        similarity = float(row[14])

        captured_str = (
            captured_raw.isoformat()
            if hasattr(captured_raw, "isoformat")
            else str(captured_raw)
        )
        merged_meta = {
            **c_meta,
            "operator": row[15],
            "doc_type": row_doc_type,
            "doc_version": row_doc_version,
            "captured_at": captured_str,
            "source_key": source_key,
            "embedding_model": row_emb_model,
            "embedding_dim": row_emb_dim,
        }
        results.append(
            {
                "operator": row[15],
                "chunk_id": chunk_id,
                "document_id": document_id,
                "chunk_index": chunk_index,
                "content": content,
                "similarity": similarity,
                "source_key": source_key,
                "source_title": source_title,
                "source_url": source_url,
                "doc_type": row_doc_type,
                "doc_version": row_doc_version,
                "captured_at": captured_str,
                "embedding_model": row_emb_model,
                "embedding_dim": row_emb_dim,
                "doc_metadata": d_meta,
                "metadata": merged_meta,
            }
        )

    return results
