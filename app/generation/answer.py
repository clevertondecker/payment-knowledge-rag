"""
Generates answers using retrieved chunks as context.
Uses Ollama (local LLM) to generate grounded responses with sources.
"""

import json
import requests
from dataclasses import dataclass

from app.retrieval.hybrid_search import hybrid_search, SearchResult

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.2"

SYSTEM_PROMPT = """You are an expert assistant on payment systems.
Answer ONLY based on the context provided below.
If the context does not contain enough information, say "I don't have enough information to answer."

Rules:
- Answer in English
- Be objective and direct
- Cite the sections where you found the information
- At the end, list the source excerpts used
- Give a confidence rating (HIGH, MEDIUM, or LOW) based on how much the context supports your answer"""


def _build_prompt(query: str, results: list[SearchResult]) -> str:
    """Build the prompt with retrieved context."""
    context_parts = []
    for i, r in enumerate(results, 1):
        context_parts.append(
            f"[Source {i}] Section: {r.section}\n{r.content}"
        )

    context = "\n\n---\n\n".join(context_parts)

    return f"""CONTEXT:
{context}

QUESTION: {query}

ANSWER:"""


def _call_ollama(system: str, prompt: str) -> str:
    """Call Ollama API to generate a response."""
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "system": system,
            "prompt": prompt,
            "stream": False,
        },
    )
    response.raise_for_status()
    return response.json()["response"]


@dataclass
class Answer:
    question: str
    answer: str
    sources: list[dict]
    num_chunks_used: int


def ask(query: str, top_k: int = 5) -> Answer:
    """Full RAG pipeline: search → build prompt → generate answer."""
    print(f"Searching for: {query}")
    results = hybrid_search(query, top_k=top_k)
    print(f"  → {len(results)} chunks found")

    if not results:
        return Answer(
            question=query,
            answer="I couldn't find relevant information in the knowledge base.",
            sources=[],
            num_chunks_used=0,
        )

    print("Generating answer...")
    prompt = _build_prompt(query, results)
    answer_text = _call_ollama(SYSTEM_PROMPT, prompt)

    sources = [
        {"section": r.section, "score": round(r.score, 4), "preview": r.content[:150]}
        for r in results
    ]

    return Answer(
        question=query,
        answer=answer_text,
        sources=sources,
        num_chunks_used=len(results),
    )
