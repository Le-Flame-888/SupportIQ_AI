from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.answer import generate_answer
from app.db import get_connection

app = FastAPI(
    title="SupportIQ AI — RAG API",
    version="0.1.0",
    description="Grounded customer support RAG API with pgvector retrieval and source citations.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten to specific frontend origin once React/Next.js is added
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=10)


class CitationItem(BaseModel):
    chunk_id: int
    heading: str | None = None
    source_title: str
    source_url: str | None = None
    similarity: float
    doc_type: str | None = None
    doc_version: str | None = None
    captured_at: str | None = None


class AskResponse(BaseModel):
    question: str
    answer: str
    citations: list[CitationItem]


@app.get("/health")
def health_check():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
            vec_ext = conn.execute(
                "SELECT 1 FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
        return {"status": "ok", "db": "connected", "pgvector": bool(vec_ext)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database health check failed: {exc}")


@app.post("/api/v1/ask", response_model=AskResponse)
def ask_question(payload: AskRequest):
    try:
        out = generate_answer(question=payload.question, top_k=payload.top_k)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"RAG pipeline error: {exc}")

    citations = [
        CitationItem(
            chunk_id=ch["chunk_id"],
            heading=ch.get("metadata", {}).get("heading"),
            source_title=ch["source_title"],
            source_url=ch["source_url"],
            similarity=round(float(ch["similarity"]), 4),
            doc_type=ch.get("doc_type"),
            doc_version=ch.get("doc_version"),
            captured_at=ch.get("captured_at"),
        )
        for ch in out["retrieved_chunks"]
    ]

    return AskResponse(
        question=out["question"],
        answer=out["answer"],
        citations=citations,
    )