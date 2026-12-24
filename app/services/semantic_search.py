
import re

from app.core.database import get_database_connection
from app.services.embeddings import generate_embeddings


QUESTION_WORDS = {
    "how", "what", "which", "when", "where",
    "why", "who", "is", "are", "was", "were",
    "the", "a", "an", "of", "to", "in",
    "for", "and", "or", "do", "does", "did",
    "can", "could", "would", "should",
    "please", "explain", "describe",
    "calculate", "calculated", "calculation",
    "computed", "compute", "formula",
    "define", "definition", "mean", "meaning"
}


def build_keyword_query(query):
    words = re.findall(r"[a-zA-Z0-9]+", query.lower())

    keywords = [
        word for word in words
        if word not in QUESTION_WORDS
    ]

    keywords = list(dict.fromkeys(keywords))

    return " ".join(keywords) if keywords else query


def search_similar_chunks(
    query,
    limit=5,
    *,
    user_id,
    min_similarity=0.45
):
    query_embedding = generate_embeddings([query])[0]
    vector = str(query_embedding)
    keyword_query = build_keyword_query(query)

    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                WITH search_query AS (
                    SELECT
                        %s::vector AS query_vector,
                        plainto_tsquery(
                            'english', %s
                        ) AS keyword_query
                ),
                candidates AS (
                    SELECT
                        d.id,
                        d.document_name,
                        d.page_number,
                        d.chunk_text,
                        1 - (
                            d.embedding <=> q.query_vector
                        ) AS similarity,
                        ts_rank_cd(
                            to_tsvector(
                                'english', d.chunk_text
                            ),
                            q.keyword_query
                        ) AS keyword_score
                    FROM document_chunks d
                    CROSS JOIN search_query q
                    WHERE d.user_id = %s
                      AND d.embedding IS NOT NULL
                )
                SELECT
                    document_name,
                    page_number,
                    chunk_text,
                    similarity
                FROM candidates
                WHERE similarity >= %s
                   OR keyword_score > 0
                ORDER BY
                    similarity
                    + LEAST(keyword_score, 1.0) * 0.5 DESC,
                    id ASC
                LIMIT %s
                """,
                (
                    vector,
                    keyword_query,
                    user_id,
                    min_similarity,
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
