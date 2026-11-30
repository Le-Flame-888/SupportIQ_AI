from pathlib import Path
import sys

# Ensures `backend/` is on sys.path when running `python scripts/init_db.py`
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import init_db

if __name__ == "__main__":
    init_db()
    print("Database schema initialized successfully.")