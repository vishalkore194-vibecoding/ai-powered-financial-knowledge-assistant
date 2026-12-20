
from app.core.database import get_database_connection
from app.services.embeddings import generate_embeddings


def search_similar_chunks(query, limit=5):
    query_embedding = generate_embeddings([query])[0]

    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    document_name,
                    chunk_text,
                    1 - (embedding <=> %s::vector) AS similarity
                FROM document_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (
                    str(query_embedding),
                    str(query_embedding),
                    limit
                )
            )

            results = cursor.fetchall()

    return [
        {
            "document_name": row[0],
            "chunk_text": row[1],
            "similarity": round(float(row[2]), 4)
        }
        for row in results
    ]
