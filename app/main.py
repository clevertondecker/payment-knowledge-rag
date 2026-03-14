"""
FastAPI application — RAG API for payment system knowledge base.
"""

import os
import tempfile
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel

from app.generation.answer import ask
from app.generation.curator import suggest_placement, add_content
from app.ingest.embeddings import ingest_file

app = FastAPI(title="Payment Knowledge Base RAG", version="0.1.0")


# --- Request/Response models ---

class QueryRequest(BaseModel):
    question: str
    top_k: int = 5


class SourceResponse(BaseModel):
    section: str
    score: float
    preview: str


class QueryResponse(BaseModel):
    question: str
    answer: str
    sources: list[SourceResponse]
    num_chunks_used: int


class IngestResponse(BaseModel):
    filename: str
    document_id: int
    message: str


class CurateRequest(BaseModel):
    content: str


class SimilarSection(BaseModel):
    section: str
    score: float


class CurateResponse(BaseModel):
    suggestion: str
    similar_sections: list[SimilarSection]


class AddContentRequest(BaseModel):
    content: str


class AddContentResponse(BaseModel):
    action: str
    message: str
    document_id: int | None = None


class HealthResponse(BaseModel):
    status: str


# --- Endpoints ---

@app.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok")


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    result = ask(request.question, top_k=request.top_k)
    return QueryResponse(
        question=result.question,
        answer=result.answer,
        sources=[SourceResponse(**s) for s in result.sources],
        num_chunks_used=result.num_chunks_used,
    )


@app.post("/ingest", response_model=IngestResponse)
def ingest(file: UploadFile = File(...)):
    allowed = {".md", ".txt", ".docx"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"File type {ext} not supported. Use: {allowed}")

    # Save uploaded file to temp location
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name

    try:
        doc_id = ingest_file(tmp_path)
        return IngestResponse(
            filename=file.filename,
            document_id=doc_id,
            message=f"File '{file.filename}' ingested successfully.",
        )
    finally:
        os.unlink(tmp_path)


@app.post("/suggest-placement", response_model=CurateResponse)
def curate(request: CurateRequest):
    result = suggest_placement(request.content)
    return CurateResponse(
        suggestion=result["suggestion"],
        similar_sections=[SimilarSection(**s) for s in result["similar_sections"]],
    )


@app.post("/add-content", response_model=AddContentResponse)
def add(request: AddContentRequest):
    result = add_content(request.content)
    return AddContentResponse(
        action=result["action"],
        message=result["message"],
        document_id=result.get("document_id"),
    )
