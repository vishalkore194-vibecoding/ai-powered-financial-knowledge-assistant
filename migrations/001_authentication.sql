BEGIN;

CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    email VARCHAR(254) UNIQUE NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    password_hash TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE document_chunks
ADD COLUMN IF NOT EXISTS user_id BIGINT REFERENCES users(id);

CREATE INDEX IF NOT EXISTS idx_document_chunks_user_id
ON document_chunks(user_id);

CREATE INDEX IF NOT EXISTS idx_document_chunks_user_filename
ON document_chunks(user_id, document_name);

CREATE INDEX IF NOT EXISTS idx_document_chunks_user_hash
ON document_chunks(user_id, file_hash);

COMMIT;
