
BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS document_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_name TEXT NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding VECTOR(384),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    page_number INTEGER,
    file_hash TEXT
);

CREATE INDEX IF NOT EXISTS idx_document_chunks_file_hash
ON document_chunks(file_hash);

COMMIT;