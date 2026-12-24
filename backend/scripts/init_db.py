from __future__ import annotations

import sys
from pathlib import Path

# Ensures `backend/` is on sys.path when running `python scripts/init_db.py`
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import get_connection, init_db

SCHEMA_MIGRATION_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS source_key TEXT,
    ADD COLUMN IF NOT EXISTS doc_type TEXT NOT NULL DEFAULT 'help_page',
    ADD COLUMN IF NOT EXISTS doc_version TEXT NOT NULL DEFAULT 'unknown',
    ADD COLUMN IF NOT EXISTS captured_at DATE NOT NULL DEFAULT CURRENT_DATE,
    ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_documents_source_key
    ON documents (source_key);

CREATE INDEX IF NOT EXISTS idx_documents_type_version
    ON documents (doc_type, doc_version);

ALTER TABLE chunks
    ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT 'gemini-embedding-001',
    ADD COLUMN IF NOT EXISTS embedding_dim INTEGER NOT NULL DEFAULT 768,
    ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
    ON chunks
    USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_chunks_model_dim
    ON chunks (embedding_model, embedding_dim);
"""


def verify_schema() -> None:
    with get_connection() as conn:
        doc_cols = [
            r[0]
            for r in conn.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'documents'
                ORDER BY ordinal_position
                """
            ).fetchall()
        ]
        chunk_cols = [
            r[0]
            for r in conn.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'chunks'
                ORDER BY ordinal_position
                """
            ).fetchall()
        ]

    print(f"Verified 'documents' columns: {', '.join(doc_cols)}")
    print(f"Verified 'chunks' columns: {', '.join(chunk_cols)}")


def main() -> None:
    init_db()
    with get_connection() as conn:
        conn.execute(SCHEMA_MIGRATION_SQL)
    verify_schema()
    print("Database schema initialized successfully.")


if __name__ == "__main__":
    main()