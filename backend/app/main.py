import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from app import uploads, voice
from app.answer import ResponseLanguage, generate_answer
from app.config import settings
from app.db import get_connection
<<<<<<< HEAD
from app.operators import AUTO_MODES, Operator, OperatorFilter, detect_operators
=======
from app.operators import Operator, OperatorFilter, resolve_operator
>>>>>>> origin/main

logger = logging.getLogger(__name__)

app = FastAPI(
    lifespan=uploads.lifespan,
    title="SupportIQ AI — RAG API",
    version="0.1.0",
    description="Grounded customer support RAG API with pgvector retrieval and source citations.",
)

app.include_router(uploads.router)
app.include_router(voice.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    language: ResponseLanguage | None = Field(
        default=None, description="Response language. Omit to follow the question."
    )
    session_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{43}$")
<<<<<<< HEAD
    operator: OperatorFilter = "auto"
=======
    operator: OperatorFilter = Field(
        default="all",
        description="When all, infer a single named operator from the question; use all for comparisons or unspecified operators.",
    )
>>>>>>> origin/main
    top_k: int = Field(default=3, ge=1, le=10)


class CitationItem(BaseModel):
    chunk_id: int
    source_scope: Literal["official", "session"] = "official"
    operator: Operator | None = "orange"
    heading: str | None = None
    source_title: str
    source_url: str | None = None
    similarity: float
    doc_type: str | None = None
    doc_version: str | None = None
    captured_at: str | None = None


class AskResponse(BaseModel):
    operator_mode: Literal["auto", "manual"]
    detected_operators: list[Operator]
    detected_operator: Operator | None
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
    uploads_for_request = uploads.store.read(payload.session_id) if payload.session_id else []
    try:
        out = generate_answer(
            question=payload.question, top_k=payload.top_k,
            operator=resolve_operator(payload.question, payload.operator),
            session_chunks=uploads_for_request, language=payload.language,
        )
    except Exception:
        logger.exception("RAG pipeline failed")
        raise HTTPException(status_code=502, detail="Internal server error") from None

    citations = [CitationItem(**cite) for cite in out["citations"]]

    auto = payload.operator in AUTO_MODES
    detected = detect_operators(payload.question) if auto else ()
    return AskResponse(
        operator_mode="auto" if auto else "manual",
        detected_operators=list(detected),
        detected_operator=detected[0] if len(detected) == 1 else None,
        question=out["question"],
        answer=out["answer"],
        abstained=bool(out.get("abstained", False)),
        model_used=out.get("model_used"),
        citations=citations,
    )
