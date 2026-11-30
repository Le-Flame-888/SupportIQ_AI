import os
from pathlib import Path
import psycopg
from dotenv import load_dotenv

# Loads .env from SupportIQ_AI/.env even if run from backend/
ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
    version = conn.execute("SELECT version()").fetchone()[0]
    print("Postgres:", version)

    conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    ext = conn.execute(
        "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector'"
    ).fetchone()
    print("pgvector:", ext)