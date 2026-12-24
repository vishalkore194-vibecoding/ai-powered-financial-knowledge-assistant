
import uuid

import pytest

from app.services import semantic_search
from app.services.semantic_search import build_keyword_query
from app.services.vector_store import save_document_chunks
from app.core.database import get_database_connection
from app.core.security import hash_password


@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "How is taxable income calculated?",
            "taxable income"
        ),
        (
            "What is adjusted gross income?",
            "adjusted gross income"
        ),
        (
            "Explain simple interest formula",
            "simple interest"
        ),
        (
            "Financial planning",
            "financial planning"
        ),
        (
            "What does AGI mean?",
            "agi"
        ),
        (
            "What is taxable taxable income?",
            "taxable income"
        ),
        (
            "What is it?",
            "it"
        ),
        (
            "123",
            "123"
        ),
    ]
)
def test_keyword_query(query, expected):
    assert build_keyword_query(query) == expected


@pytest.fixture
def hybrid_users():
    user_ids = []

    try:
        with get_database_connection() as conn:
            with conn.cursor() as cur:
                for _ in range(2):
                    email = f"hybrid-{uuid.uuid4().hex}@example.com"

                    cur.execute(
                        """
                        INSERT INTO users
                            (email, full_name, password_hash)
                        VALUES (%s, %s, %s)
                        RETURNING id
                        """,
                        (
                            email,
                            "Hybrid Test User",
                            hash_password(uuid.uuid4().hex)
                        )
                    )

                    user_ids.append(cur.fetchone()[0])

        yield user_ids

    finally:
        if user_ids:
            with get_database_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        DELETE FROM document_chunks
                        WHERE user_id = ANY(%s)
                        """,
                        (user_ids,)
                    )

                    cur.execute(
                        """
                        DELETE FROM users
                        WHERE id = ANY(%s)
                        """,
                        (user_ids,)
                    )


def test_keyword_retrieval_below_threshold(
    monkeypatch,
    hybrid_users
):
    owner_id, other_id = hybrid_users

    query_vector = [1.0] + [0.0] * 383
    document_vector = [0.0, 1.0] + [0.0] * 382

    monkeypatch.setattr(
        semantic_search,
        "generate_embeddings",
        lambda texts: [query_vector]
    )

    filename = f"tax-{uuid.uuid4().hex}.pdf"

    save_document_chunks(
        filename,
        [
            "Subtract line 14 from line 11b. "
            "This is your taxable income."
        ],
        [document_vector],
        [2],
        uuid.uuid4().hex,
        owner_id
    )

    results = semantic_search.search_similar_chunks(
        "How is taxable income calculated?",
        user_id=owner_id
    )

    assert len(results) == 1
    assert results[0]["document_name"] == filename
    assert results[0]["page_number"] == 2
    assert results[0]["similarity"] < 0.45

    other_results = semantic_search.search_similar_chunks(
        "How is taxable income calculated?",
        user_id=other_id
    )

    assert other_results == []

    unrelated_results = semantic_search.search_similar_chunks(
        "Quantum physics",
        user_id=owner_id
    )

    assert unrelated_results == []
