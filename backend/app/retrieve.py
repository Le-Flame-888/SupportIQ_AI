from google import genai
from google.genai import types
from app.config import settings
from app.db import get_connection

client = genai.Client(api_key=settings.gemini_api_key)


def embed_query(query: str) -> list[float]:
    response = client.models.embed_content(
        model=settings.embedding_model,
        contents=query,
        config=types.EmbedContentConfig(
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=settings.embedding_dim,
        ),
    )
    return response.embeddings[0].values


def retrieve_chunks(query: str, top_k: int = 3) -> list[dict]:
    query_embedding = embed_query(query)

    sql = """
    SELECT
        c.id,
        c.chunk_index,
        c.content,
        c.metadata,
        d.source_title,
        d.source_url,
        1 - (c.embedding <=> %s::vector) AS similarity
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    ORDER BY c.embedding <=> %s::vector
    LIMIT %s
    """

    with get_connection() as conn:
        rows = conn.execute(sql, (query_embedding, query_embedding, top_k)).fetchall()

    results = []
    for row in rows:
        results.append(
            {
                "chunk_id": row[0],
                "chunk_index": row[1],
                "content": row[2],
                "metadata": row[3] or {},
                "source_title": row[4],
                "source_url": row[5],
                "similarity": float(row[6]),
            }
        )
    return results