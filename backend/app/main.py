import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app.answer import generate_answer
from app.config import settings
from app.db import get_connection
from app.operators import Operator, OperatorFilter

logger = logging.getLogger(__name__)

app = FastAPI(
    title="SupportIQ AI — RAG API",
    version="0.1.0",
    description="Grounded customer support RAG API with pgvector retrieval and source citations.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    operator: OperatorFilter = "orange"
    top_k: int = Field(default=3, ge=1, le=10)


class CitationItem(BaseModel):
    chunk_id: int
    operator: Operator = "orange"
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
    abstained: bool = False
    model_used: str | None = None
    citations: list[CitationItem]


@app.get("/")
def root():
    return {
        "service": "SupportIQ AI — RAG API",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
        "ask": "/api/v1/ask",
    }


@app.get("/health")
def health_check():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
            vec_ext = conn.execute(
                "SELECT 1 FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
        return {"status": "ok", "db": "connected", "pgvector": bool(vec_ext)}
    except Exception:
        logger.exception("Database health check failed")
        raise HTTPException(status_code=503, detail="Internal server error") from None


@app.post("/api/v1/ask", response_model=AskResponse)
def ask_question(payload: AskRequest):
    try:
        out = generate_answer(
            question=payload.question, top_k=payload.top_k, operator=payload.operator
        )
    except Exception:
        logger.exception("RAG pipeline failed")
        raise HTTPException(status_code=502, detail="Internal server error") from None

    citations = [CitationItem(**cite) for cite in out["citations"]]

    return AskResponse(
        question=out["question"],
        answer=out["answer"],
        abstained=bool(out.get("abstained", False)),
        model_used=out.get("model_used"),
        citations=citations,
    )
