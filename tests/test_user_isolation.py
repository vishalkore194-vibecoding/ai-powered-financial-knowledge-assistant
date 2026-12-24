
import hashlib
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from main import app
from app.core.database import get_database_connection
from app.routes import search
from app.services import semantic_search
from app.services.vector_store import save_document_chunks


client = TestClient(app)

PASSWORD = "Isolation-Test-Password-2026!"
EMBEDDING = [0.1] * 384


@pytest.fixture
def two_users():
    users = []

    try:
        for name in ["User A", "User B"]:
            email = f"isolation_{uuid4().hex}@example.com"

            response = client.post(
                "/auth/register",
                json={
                    "full_name": name,
                    "email": email,
                    "password": PASSWORD
                }
            )

            assert response.status_code == 201

            user_id = response.json()["user"]["id"]

            user = {"id": user_id}
            users.append(user)

            login = client.post(
                "/auth/login",
                data={
                    "username": email,
                    "password": PASSWORD
                }
            )

            assert login.status_code == 200

            token = login.json()["access_token"]

            user["headers"] = {
                "Authorization": f"Bearer {token}"
            }

        yield users

    finally:
        with get_database_connection() as connection:
            for user in users:
                connection.execute(
                    "DELETE FROM document_chunks WHERE user_id = %s",
                    (user["id"],)
                )

                connection.execute(
                    "DELETE FROM users WHERE id = %s",
                    (user["id"],)
                )


def seed_document(user, filename, content):
    file_hash = hashlib.sha256(
        content.encode()
    ).hexdigest()

    return save_document_chunks(
        filename,
        [content],
        [EMBEDDING],
        [1],
        file_hash,
        user["id"]
    )


def test_anonymous_list_blocked():
    assert client.get("/documents").status_code == 401


def test_anonymous_search_blocked():
    response = client.post(
        "/search",
        json={"query": "Financial planning"}
    )

    assert response.status_code == 401


def test_anonymous_delete_blocked():
    response = client.delete(
        "/documents/test.pdf"
    )

    assert response.status_code == 401


def test_anonymous_upload_blocked():
    response = client.post(
        "/documents/upload",
        files={
            "files": (
                "test.pdf",
                b"test",
                "application/pdf"
            )
        }
    )

    assert response.status_code == 401


def test_document_list_isolation(two_users):
    user_a, user_b = two_users

    seed_document(
        user_a,
        "private-a.pdf",
        "Private information belonging to User A"
    )

    seed_document(
        user_b,
        "private-b.pdf",
        "Private information belonging to User B"
    )

    response_a = client.get(
        "/documents",
        headers=user_a["headers"]
    )

    response_b = client.get(
        "/documents",
        headers=user_b["headers"]
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    names_a = [
        doc["filename"]
        for doc in response_a.json()["documents"]
    ]

    names_b = [
        doc["filename"]
        for doc in response_b.json()["documents"]
    ]

    assert names_a == ["private-a.pdf"]
    assert names_b == ["private-b.pdf"]


def test_cross_user_delete_blocked(two_users):
    user_a, user_b = two_users

    seed_document(
        user_a,
        "private.pdf",
        "Confidential financial document"
    )

    response = client.delete(
        "/documents/private.pdf",
        headers=user_b["headers"]
    )

    assert response.status_code == 404

    owner_response = client.get(
        "/documents",
        headers=user_a["headers"]
    )

    assert owner_response.status_code == 200
    assert owner_response.json()["total_documents"] == 1


def test_owner_can_delete_document(two_users):
    user_a, user_b = two_users

    seed_document(
        user_a,
        "shared-name.pdf",
        "User A financial document"
    )

    seed_document(
        user_b,
        "shared-name.pdf",
        "User B financial document"
    )

    response = client.delete(
        "/documents/shared-name.pdf",
        headers=user_a["headers"]
    )

    assert response.status_code == 200

    remaining = client.get(
        "/documents",
        headers=user_b["headers"]
    )

    assert remaining.status_code == 200
    assert remaining.json()["total_documents"] == 1


def test_same_file_allowed_for_different_users(two_users):
    user_a, user_b = two_users

    content = "Common financial document"

    assert seed_document(
        user_a,
        "finance.pdf",
        content
    ) == 1

    assert seed_document(
        user_b,
        "finance.pdf",
        content
    ) == 1


def test_duplicate_filename_blocked_for_same_user(two_users):
    user_a, _ = two_users

    seed_document(
        user_a,
        "duplicate.pdf",
        "Original content"
    )

    with pytest.raises(ValueError, match="already exists"):
        seed_document(
            user_a,
            "duplicate.pdf",
            "Different content"
        )


def test_duplicate_hash_blocked_for_same_user(two_users):
    user_a, _ = two_users

    seed_document(
        user_a,
        "original.pdf",
        "Identical content"
    )

    with pytest.raises(ValueError, match="already been uploaded"):
        seed_document(
            user_a,
            "renamed.pdf",
            "Identical content"
        )


def test_semantic_search_isolation(two_users, monkeypatch):
    user_a, user_b = two_users

    seed_document(
        user_a,
        "secret-a.pdf",
        "Confidential financial information for User A"
    )

    seed_document(
        user_b,
        "secret-b.pdf",
        "Confidential financial information for User B"
    )

    monkeypatch.setattr(
        semantic_search,
        "generate_embeddings",
        lambda texts: [EMBEDDING]
    )

    results_a = semantic_search.search_similar_chunks(
        "Confidential financial information",
        user_id=user_a["id"]
    )

    results_b = semantic_search.search_similar_chunks(
        "Confidential financial information",
        user_id=user_b["id"]
    )

    assert len(results_a) == 1
    assert len(results_b) == 1

    assert results_a[0]["document_name"] == "secret-a.pdf"
    assert results_b[0]["document_name"] == "secret-b.pdf"


def test_search_api_isolation(two_users, monkeypatch):
    user_a, user_b = two_users

    seed_document(
        user_a,
        "private-a.pdf",
        "User A private financial information"
    )

    seed_document(
        user_b,
        "private-b.pdf",
        "User B private financial information"
    )

    monkeypatch.setattr(
        semantic_search,
        "generate_embeddings",
        lambda texts: [EMBEDDING]
    )

    monkeypatch.setattr(
        search,
        "generate_answer",
        lambda query, results: " ".join(
            item["chunk_text"] for item in results
        )
    )

    response = client.post(
        "/search",
        headers=user_a["headers"],
        json={
            "query": "Private financial information"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_results"] == 1
    assert "User A" in data["answer"]
    assert "User B" not in data["answer"]
    assert data["results"][0]["document_name"] == "private-a.pdf"
