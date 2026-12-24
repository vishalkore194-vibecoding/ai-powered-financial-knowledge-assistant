
from app.core.database import get_database_connection
from app.services.embeddings import generate_embeddings


def search_similar_chunks(
    query,
    limit=5,
    *,
    user_id,
    min_similarity=0.45
):
    query_embedding = generate_embeddings([query])[0]

    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    document_name,
                    page_number,
                    chunk_text,
                    1 - (embedding <=> %s::vector) AS similarity
                FROM document_chunks
                WHERE user_id = %s
                AND embedding IS NOT NULL
                AND 1 - (embedding <=> %s::vector) >= %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (
                    str(query_embedding),
                    user_id,
                    str(query_embedding),
                    min_similarity,
                    str(query_embedding),
                    limit
                )
            )

            results = cursor.fetchall()

    return [
        {
            "document_name": row[0],
            "page_number": row[1],
            "chunk_text": row[2],
            "similarity": round(float(row[3]), 4)
        }
        for row in results
    ]
