
from app.core.database import get_database_connection


def save_document_chunks(document_name, chunks, embeddings):
    if len(chunks) != len(embeddings):
        raise ValueError("Chunks and embeddings must have equal lengths.")

    if not chunks:
        return 0

    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            for chunk, embedding in zip(chunks, embeddings):
                cursor.execute(
                    """
                    INSERT INTO document_chunks
                    (document_name, chunk_text, embedding)
                    VALUES (%s, %s, %s::vector)
                    """,
                    (document_name, chunk, str(embedding))
                )

    return len(chunks)
