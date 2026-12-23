
import hashlib
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.core.database import get_database_connection
from app.services.embeddings import generate_embeddings
from app.services.vector_store import save_document_chunks


DOCUMENT_NAME = "__concurrency_lock_test__.pdf"
TEST_CONTENT = b"Temporary concurrent upload test"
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


def test_concurrent_uploads_prevent_duplicates():
    cleanup_test_document()

    try:
        chunks = ["Temporary concurrent upload test chunk"]
        embeddings = generate_embeddings(chunks)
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
