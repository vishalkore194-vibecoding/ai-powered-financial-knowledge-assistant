-- Run once against a new local development database. Existing data is not deleted.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS document_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_name TEXT NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL,
    page_number INTEGER NOT NULL CHECK (page_number > 0),
    file_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS document_chunks_document_name_idx ON document_chunks (document_name);
CREATE INDEX IF NOT EXISTS document_chunks_file_hash_idx ON document_chunks (file_hash);
