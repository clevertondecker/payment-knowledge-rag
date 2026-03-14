"""
Generates embeddings (local or OpenAI) and stores chunks in PostgreSQL.
"""

import numpy as np

from app.config import settings
from app.db import get_connection, get_cursor
from app.ingest.chunker import Chunk

BATCH_SIZE = 50

# Local model — runs on your machine, free, no API key
LOCAL_MODEL_NAME = "all-MiniLM-L6-v2"  # 384 dimensions, ~90MB download
_local_model = None


def _get_local_model():
    """Lazy-load the local model (downloads on first use)."""
    global _local_model
    if _local_model is None:
        from sentence_transformers import SentenceTransformer
        print(f"  Loading local model '{LOCAL_MODEL_NAME}' (first time downloads ~90MB)...")
        _local_model = SentenceTransformer(LOCAL_MODEL_NAME)
    return _local_model


def generate_embeddings_local(texts: list[str]) -> list[list[float]]:
    """Generate embeddings locally with sentence-transformers."""
    model = _get_local_model()
    embeddings = model.encode(texts, show_progress_bar=True)
    return embeddings.tolist()


def generate_embeddings_openai(texts: list[str]) -> list[list[float]]:
    """Generate embeddings via OpenAI API."""
    from openai import OpenAI
    client = OpenAI(api_key=settings.openai_api_key)
    all_embeddings = []

    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        response = client.embeddings.create(
            model="text-embedding-3-small", input=batch
        )
        batch_embeddings = [item.embedding for item in response.data]
        all_embeddings.extend(batch_embeddings)

    return all_embeddings


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Route to local or OpenAI based on config."""
    if settings.openai_api_key:
        print("  Using OpenAI embeddings")
        return generate_embeddings_openai(texts)
    else:
        print("  Using local embeddings (all-MiniLM-L6-v2)")
        return generate_embeddings_local(texts)


def store_document(filename: str, source_type: str) -> int:
    """Insert a document record and return its id."""
    conn = get_connection()
    try:
        cur = get_cursor(conn)
        cur.execute(
            """
            INSERT INTO documents (filename, source_type)
            VALUES (%s, %s)
            ON CONFLICT (filename) DO UPDATE SET ingested_at = now()
            RETURNING id
            """,
            (filename, source_type),
        )
        doc_id = cur.fetchone()["id"]
        conn.commit()
        return doc_id
    finally:
        conn.close()


def store_chunks(doc_id: int, chunks: list[Chunk], embeddings: list[list[float]]):
    """Insert chunks with their embeddings into PostgreSQL."""
    conn = get_connection()
    try:
        cur = get_cursor(conn)

        # Remove old chunks for this document (re-ingestion)
        cur.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))

        for chunk, embedding in zip(chunks, embeddings):
            cur.execute(
                """
                INSERT INTO chunks
                    (document_id, chunk_index, title, section, topic, entity, content, embedding)
                VALUES
                    (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    doc_id,
                    chunk.chunk_index,
                    chunk.title,
                    chunk.section,
                    chunk.topic,
                    chunk.entity,
                    chunk.content,
                    np.array(embedding),
                ),
            )

        conn.commit()
    finally:
        conn.close()


def ingest_file(filepath: str):
    """Full pipeline: parse → chunk → embed → store."""
    from pathlib import Path
    from app.ingest.parser import parse_file
    from app.ingest.chunker import chunk_by_sections

    path = Path(filepath)
    print(f"Parsing {path.name}...")
    text = parse_file(filepath)

    print("Chunking...")
    chunks = chunk_by_sections(text)
    print(f"  → {len(chunks)} chunks created")

    print("Generating embeddings...")
    texts = [c.content for c in chunks]
    embeddings = generate_embeddings(texts)
    print(f"  → {len(embeddings)} embeddings generated")

    print("Storing in database...")
    doc_id = store_document(path.name, path.suffix.lstrip("."))
    store_chunks(doc_id, chunks, embeddings)
    print(f"  → Document stored with id={doc_id}")

    return doc_id
