import time
from google import genai
from google.genai import types
from google.genai.errors import APIError, ServerError
from app.config import settings
from app.retrieve import retrieve_chunks

client = genai.Client(api_key=settings.gemini_api_key)

FALLBACK_MODELS = [
    settings.llm_model,
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
]

SYSTEM_PROMPT = """You are a customer support assistant for Orange Money Morocco.
Answer the user's question using ONLY the provided FAQ context chunks.
Rules:
1. If the answer is not clearly supported by the provided context, say that you do not have that information in the available FAQ and do not guess or invent rules.
2. You may understand and respond in the user's language (French or Darija/Arabic as appropriate), while keeping numbers, amounts (DH), and rules 100% faithful to the context.
3. Cite the exact source heading/URL from the context for every claim made.
"""


def _call_gemini_with_fallback(prompt: str, retries_per_model: int = 2, base_delay: float = 1.5):
    # Deduplicate while preserving order
    models_to_try = list(dict.fromkeys(FALLBACK_MODELS))
    last_err = None

    for model_name in models_to_try:
        for attempt in range(retries_per_model):
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.1,
                    ),
                )
            except ServerError as e:
                last_err = e
                if attempt < retries_per_model - 1:
                    time.sleep(base_delay * (2 ** attempt))
            except APIError as e:
                # Skip unavailable/not-found fallback names cleanly
                last_err = e
                break

    raise last_err


def generate_answer(question: str, top_k: int = 3) -> dict:
    chunks = retrieve_chunks(question, top_k=top_k)

    context_blocks = []
    for i, ch in enumerate(chunks, start=1):
        heading = ch["metadata"].get("heading", f"Chunk {ch['chunk_index']}")
        context_blocks.append(
            f"[Source {i}] Heading: {heading} | URL: {ch['source_url']} | Similarity: {ch['similarity']:.3f}\n"
            f"{ch['content']}"
        )

    prompt = (
        "FAQ Context:\n"
        + "\n\n---\n\n".join(context_blocks)
        + f"\n\nUser Question: {question}"
    )

    response = _call_gemini_with_fallback(prompt)

    return {
        "question": question,
        "answer": response.text,
        "retrieved_chunks": chunks,
    }