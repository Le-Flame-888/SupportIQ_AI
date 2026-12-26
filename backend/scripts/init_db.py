from __future__ import annotations

import sys
from pathlib import Path

# Ensures `backend/` is on sys.path when running `python scripts/init_db.py`
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import get_connection, init_db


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
    verify_schema()
    print("Database schema initialized successfully.")


if __name__ == "__main__":
    main()