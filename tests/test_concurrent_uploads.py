
import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest

from app.core.database import get_database_connection
from app.core.security import hash_password
from app.services.embeddings import generate_embeddings
from app.services.vector_store import save_document_chunks


@pytest.fixture
def test_user_id():
    email = f"concurrency_{uuid4().hex}@example.com"

    with get_database_connection() as connection:
        user_id = connection.execute(
            """
            INSERT INTO users
            (email, full_name, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (
                email,
                "Concurrency Test",
                hash_password("Concurrency-Test-Password!")
            )
        ).fetchone()[0]

    try:
        yield user_id

    finally:
        with get_database_connection() as connection:
            connection.execute(
                "DELETE FROM document_chunks WHERE user_id = %s",
                (user_id,)
            )

            connection.execute(
                "DELETE FROM users WHERE id = %s",
                (user_id,)
            )


def test_concurrent_uploads_prevent_duplicates(test_user_id):
    filename = f"concurrency_{uuid4().hex}.pdf"

    file_hash = hashlib.sha256(
        filename.encode()
    ).hexdigest()

    chunks = ["Temporary concurrent upload test chunk"]
    embeddings = generate_embeddings(chunks)

    barrier = Barrier(2)

    def upload():
        barrier.wait(timeout=30)

        try:
            saved = save_document_chunks(
                filename,
                chunks,
                embeddings,
                [1],
                file_hash,
                test_user_id
            )

            return ("success", saved)

        except ValueError as error:
            return ("rejected", str(error))

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(upload)
            for _ in range(2)
        ]

        results = [
            future.result()
            for future in futures
        ]

    successful = [
        result for result in results
        if result[0] == "success"
    ]

    rejected = [
        result for result in results
        if result[0] == "rejected"
    ]

    assert len(successful) == 1
    assert successful[0][1] == 1

    assert len(rejected) == 1
    assert "already exists" in rejected[0][1]

    with get_database_connection() as connection:
        count = connection.execute(
            """
            SELECT COUNT(*)
            FROM document_chunks
            WHERE document_name = %s
            AND user_id = %s
            """,
            (filename, test_user_id)
        ).fetchone()[0]

    assert count == 1
