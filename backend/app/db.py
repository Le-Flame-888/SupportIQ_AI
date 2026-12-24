from contextlib import contextmanager
import psycopg
from pgvector.psycopg import register_vector
from app.config import settings

SCHEMA_SQL = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id SERIAL PRIMARY KEY,
    source_title TEXT NOT NULL,
    source_url TEXT,
    language TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chunks (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    metadata JSONB DEFAULT '{{}}'::jsonb,
    embedding vector({settings.embedding_dim}),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE documents
    ADD COLUMN IF NOT EXISTS operator TEXT NOT NULL DEFAULT 'orange'
        CHECK (operator IN ('orange', 'inwi', 'iam')),
    ADD COLUMN IF NOT EXISTS source_key TEXT,
    ADD COLUMN IF NOT EXISTS doc_type TEXT NOT NULL DEFAULT 'help_page',
    ADD COLUMN IF NOT EXISTS doc_version TEXT NOT NULL DEFAULT 'unknown',
    ADD COLUMN IF NOT EXISTS captured_at DATE NOT NULL DEFAULT CURRENT_DATE,
    ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb;

CREATE UNIQUE INDEX IF NOT EXISTS uq_documents_operator_source_key
    ON documents (operator, source_key);
-- Older deployments used either a UNIQUE constraint or a standalone index.
ALTER TABLE documents DROP CONSTRAINT IF EXISTS uq_documents_source_key;
DROP INDEX IF EXISTS uq_documents_source_key;

CREATE INDEX IF NOT EXISTS idx_documents_type_version
    ON documents (doc_type, doc_version);

ALTER TABLE chunks
    ADD COLUMN IF NOT EXISTS operator TEXT NOT NULL DEFAULT 'orange'
        CHECK (operator IN ('orange', 'inwi', 'iam')),
    ADD COLUMN IF NOT EXISTS embedding_model TEXT NOT NULL DEFAULT 'gemini-embedding-001',
    ADD COLUMN IF NOT EXISTS embedding_dim INTEGER NOT NULL DEFAULT 768,
    ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb;

CREATE INDEX IF NOT EXISTS idx_chunks_model_dim
    ON chunks (embedding_model, embedding_dim);

CREATE INDEX IF NOT EXISTS idx_chunks_embedding
ON chunks USING hnsw (embedding vector_cosine_ops);
"""


@contextmanager
def get_connection():
    with psycopg.connect(settings.database_url) as conn:
        register_vector(conn)
        yield conn


def init_db() -> None:
    # Bootstrap the extension before normal connections register its types.
    with psycopg.connect(settings.database_url) as conn:
        conn.execute(SCHEMA_SQL)
