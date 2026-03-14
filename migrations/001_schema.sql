-- Enable extensions
CREATE EXTENSION IF NOT EXISTS vector;

-- Documents: one row per ingested file
CREATE TABLE IF NOT EXISTS documents (
    id          SERIAL PRIMARY KEY,
    filename    TEXT NOT NULL UNIQUE,
    source_type TEXT NOT NULL,           -- 'md', 'txt', 'docx'
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    metadata    JSONB DEFAULT '{}'
);

-- Chunks: one row per text segment
CREATE TABLE IF NOT EXISTS chunks (
    id          SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    title       TEXT,                     -- document title
    section     TEXT,                     -- heading the chunk belongs to
    topic       TEXT,                     -- e.g. 'routing', 'settlement'
    entity      TEXT,                     -- e.g. 'Merchant Account', 'PayFac'
    content     TEXT NOT NULL,
    content_tsv TSVECTOR,                -- for full-text search
    embedding   vector(384),             -- all-MiniLM-L6-v2 (local) or change to 1536 for OpenAI
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 1);

CREATE INDEX IF NOT EXISTS idx_chunks_tsv ON chunks
    USING gin (content_tsv);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks (document_id);

-- Auto-update tsvector on insert/update
CREATE OR REPLACE FUNCTION chunks_tsv_trigger() RETURNS trigger AS $$
BEGIN
    NEW.content_tsv := to_tsvector('english', NEW.content);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_chunks_tsv ON chunks;
CREATE TRIGGER trg_chunks_tsv
    BEFORE INSERT OR UPDATE OF content ON chunks
    FOR EACH ROW EXECUTE FUNCTION chunks_tsv_trigger();
