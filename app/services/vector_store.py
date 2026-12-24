
from app.core.database import get_database_connection


def save_document_chunks(
    document_name,
    chunks,
    embeddings,
    page_numbers,
    file_hash,
    user_id
):
    if not (
        len(chunks) == len(embeddings) == len(page_numbers)
    ):
        raise ValueError(
            "Chunks, embeddings and page numbers must have equal lengths."
        )

    if not chunks:
        return 0

    lock_keys = sorted([
        f"user:{user_id}:filename:{document_name}",
        f"user:{user_id}:hash:{file_hash}"
    ])

    with get_database_connection() as connection:
        with connection.cursor() as cursor:

            for lock_key in lock_keys:
                cursor.execute(
                    """
                    SELECT pg_advisory_xact_lock(
                        hashtextextended(%s, 0)
                    )
                    """,
                    (lock_key,)
                )

            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM document_chunks
                    WHERE user_id = %s
                    AND document_name = %s
                )
                """,
                (user_id, document_name)
            )

            if cursor.fetchone()[0]:
                raise ValueError(
                    "A document with this filename already exists."
                )

            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM document_chunks
                    WHERE user_id = %s
                    AND file_hash = %s
                )
                """,
                (user_id, file_hash)
            )

            if cursor.fetchone()[0]:
                raise ValueError(
                    "This PDF has already been uploaded, "
                    "even if its filename is different."
                )

            for chunk, embedding, page_number in zip(
                chunks, embeddings, page_numbers
            ):
                cursor.execute(
                    """
                    INSERT INTO document_chunks
                    (
                        document_name,
                        chunk_text,
                        embedding,
                        page_number,
                        file_hash,
                        user_id
                    )
                    VALUES (%s, %s, %s::vector, %s, %s, %s)
                    """,
                    (
                        document_name,
                        chunk,
                        str(embedding),
                        page_number,
                        file_hash,
                        user_id
                    )
                )

    return len(chunks)
