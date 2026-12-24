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
