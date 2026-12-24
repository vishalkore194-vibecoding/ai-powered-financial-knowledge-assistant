
import hashlib
import os
import uuid

import pytest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.core.database import get_database_connection
from app.services.vector_store import save_document_chunks


DOCUMENT_NAME = f"__concurrency_lock_test_{uuid.uuid4().hex}__.pdf"
TEST_CONTENT = DOCUMENT_NAME.encode()
FILE_HASH = hashlib.sha256(TEST_CONTENT).hexdigest()


def cleanup_test_document():
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM document_chunks WHERE document_name = %s",
                (DOCUMENT_NAME,)
            )


def upload_test_document(barrier, chunks, embeddings):
    barrier.wait()

    try:
        saved = save_document_chunks(
            DOCUMENT_NAME,
            chunks,
            embeddings,
            [1],
            FILE_HASH
        )
        return ("success", saved)

    except ValueError as error:
        return ("rejected", str(error))


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="Set TEST_DATABASE_URL to a disposable pgvector database")
def test_concurrent_uploads_prevent_duplicates(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    cleanup_test_document()

    try:
        chunks = ["Temporary concurrent upload test chunk"]
        embeddings = [[1.0] + [0.0] * 383]
        barrier = Barrier(2)

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(
                    upload_test_document,
                    barrier,
                    chunks,
                    embeddings
                )
                for _ in range(2)
            ]

            results = [future.result() for future in futures]

        successful = [r for r in results if r[0] == "success"]
        rejected = [r for r in results if r[0] == "rejected"]

        assert len(successful) == 1
        assert successful[0][1] == 1
        assert len(rejected) == 1
        assert "already exists" in rejected[0][1]

        with get_database_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM document_chunks
                    WHERE document_name = %s
                    """,
                    (DOCUMENT_NAME,)
                )
                count = cursor.fetchone()[0]

        assert count == 1

    finally:
        cleanup_test_document()
