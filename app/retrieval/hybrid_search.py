"""
Hybrid search: combines vector (semantic) and lexical (full-text) search
using Reciprocal Rank Fusion (RRF).
"""

import numpy as np
from dataclasses import dataclass

from app.db import get_connection, get_cursor
from app.ingest.embeddings import generate_embeddings


@dataclass
class SearchResult:
    chunk_id: int
    content: str
    section: str
    topic: str
    entity: str
    score: float


# --- Part 2: Vector search ---

def _search_vector(query: str, top_k: int) -> list[SearchResult]:
    """Search by semantic similarity using embeddings."""
    query_embedding = generate_embeddings([query])[0]

    conn = get_connection()
    try:
        cur = get_cursor(conn)
        cur.execute(
            """
            SELECT id, content, section, topic, entity,
                   1 - (embedding <=> %s) AS score
            FROM chunks
            ORDER BY embedding <=> %s
            LIMIT %s
            """,
            (np.array(query_embedding), np.array(query_embedding), top_k),
        )
        rows = cur.fetchall()
        return [
            SearchResult(
                chunk_id=row["id"],
                content=row["content"],
                section=row["section"],
                topic=row["topic"],
                entity=row["entity"],
                score=float(row["score"]),
            )
            for row in rows
        ]
    finally:
        conn.close()


# --- Part 3: Lexical search ---

def _search_lexical(query: str, top_k: int) -> list[SearchResult]:
    """Search by exact words using PostgreSQL full-text search."""
    conn = get_connection()
    try:
        cur = get_cursor(conn)
        cur.execute(
            """
            SELECT id, content, section, topic, entity,
                   ts_rank(content_tsv, plainto_tsquery('english', %s)) AS score
            FROM chunks
            WHERE content_tsv @@ plainto_tsquery('english', %s)
            ORDER BY score DESC
            LIMIT %s
            """,
            (query, query, top_k),
        )
        rows = cur.fetchall()
        return [
            SearchResult(
                chunk_id=row["id"],
                content=row["content"],
                section=row["section"],
                topic=row["topic"],
                entity=row["entity"],
                score=float(row["score"]),
            )
            for row in rows
        ]
    finally:
        conn.close()


# --- Part 4: Reciprocal Rank Fusion ---

def _fuse_rrf(
    vector_results: list[SearchResult],
    lexical_results: list[SearchResult],
    k: int = 60,
) -> list[SearchResult]:
    """Combine two rankings using RRF. Higher score = more relevant."""
    # Map chunk_id → SearchResult (keep the object for later)
    all_results: dict[int, SearchResult] = {}
    scores: dict[int, float] = {}

    for rank, result in enumerate(vector_results):
        all_results[result.chunk_id] = result
        scores[result.chunk_id] = scores.get(result.chunk_id, 0) + 1 / (k + rank + 1)

    for rank, result in enumerate(lexical_results):
        all_results[result.chunk_id] = result
        scores[result.chunk_id] = scores.get(result.chunk_id, 0) + 1 / (k + rank + 1)

    # Sort by fused score
    sorted_ids = sorted(scores, key=scores.get, reverse=True)

    fused = []
    for chunk_id in sorted_ids:
        result = all_results[chunk_id]
        result.score = scores[chunk_id]
        fused.append(result)

    return fused


# --- Part 5: Main function ---

def hybrid_search(query: str, top_k: int = 5) -> list[SearchResult]:
    """Run hybrid search: vector + lexical + RRF fusion."""
    fetch_k = top_k * 2  # fetch more to give RRF enough candidates

    vector_results = _search_vector(query, fetch_k)
    lexical_results = _search_lexical(query, fetch_k)

    fused = _fuse_rrf(vector_results, lexical_results)

    return fused[:top_k]
