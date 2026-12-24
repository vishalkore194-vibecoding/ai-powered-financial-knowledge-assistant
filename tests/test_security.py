
from fastapi.testclient import TestClient

from main import app
from app.core.security import get_current_user


client = TestClient(app)


def test_security_headers():

    response = client.get("/health")

    assert response.status_code == 200

    assert response.headers["X-Frame-Options"] == "DENY"

    assert response.headers["X-Content-Type-Options"] == "nosniff"

    assert response.headers["Referrer-Policy"] == "no-referrer"

    assert "no-store" in response.headers["Cache-Control"]


def test_content_security_policy():

    response = client.get("/")

    policy = response.headers["Content-Security-Policy"]

    assert "frame-ancestors 'none'" in policy

    assert "object-src 'none'" in policy


def test_password_not_exposed_in_validation_error():

    password = "short-test"

    response = client.post(
        "/auth/register",
        json={
            "full_name": "Security Test",
            "email": "security@example.com",
            "password": password
        }
    )

    assert response.status_code == 422

    assert password not in response.text

    for error in response.json()["detail"]:
        assert "input" not in error
        assert "ctx" not in error


def test_login_rate_limit():

    for _ in range(5):

        response = client.post(
            "/auth/login",
            data={
                "username": "nonexistent-security@example.com",
                "password": "invalid-test-password"
            }
        )

        assert response.status_code == 401

    response = client.post(
        "/auth/login",
        data={
            "username": "nonexistent-security@example.com",
            "password": "invalid-test-password"
        }
    )

    assert response.status_code == 429

    assert "Retry-After" in response.headers


def test_registration_rate_limit(monkeypatch):

    monkeypatch.setattr(
        "app.routes.auth.hash_password",
        lambda password: "test-hash"
    )

    from psycopg.errors import UniqueViolation

    def duplicate_account():
        raise UniqueViolation("Simulated duplicate account")

    monkeypatch.setattr(
        "app.routes.auth.get_database_connection",
        duplicate_account
    )

    for _ in range(3):

        response = client.post(
            "/auth/register",
            json={
                "full_name": "Security Test",
                "email": "security@example.com",
                "password": "test-password-123"
            }
        )

        assert response.status_code == 409

    response = client.post(
        "/auth/register",
        json={
            "full_name": "Security Test",
            "email": "security@example.com",
            "password": "test-password-123"
        }
    )

    assert response.status_code == 429


def test_search_rate_limit(monkeypatch):

    app.dependency_overrides[get_current_user] = lambda: {
        "id": 90001,
        "email": "test@example.com",
        "full_name": "Security Test",
        "is_active": True
    }

    monkeypatch.setattr(
        "app.routes.search.search_similar_chunks",
        lambda *args, **kwargs: []
    )

    monkeypatch.setattr(
        "app.routes.search.generate_answer",
        lambda *args, **kwargs: "Test answer"
    )

    try:

        for _ in range(10):

            response = client.post(
                "/search",
                json={"query": "Financial test question"}
            )

            assert response.status_code == 200

        response = client.post(
            "/search",
            json={"query": "Financial test question"}
        )

        assert response.status_code == 429

    finally:

        app.dependency_overrides.pop(
            get_current_user,
            None
        )


def test_rate_limits_are_user_specific(monkeypatch):

    user = {"id": 90001}

    app.dependency_overrides[get_current_user] = lambda: {
        "id": user["id"],
        "email": "test@example.com",
        "full_name": "Security Test",
        "is_active": True
    }

    monkeypatch.setattr(
        "app.routes.search.search_similar_chunks",
        lambda *args, **kwargs: []
    )

    monkeypatch.setattr(
        "app.routes.search.generate_answer",
        lambda *args, **kwargs: "Test answer"
    )

    try:

        for _ in range(10):

            response = client.post(
                "/search",
                json={"query": "Test question"}
            )

            assert response.status_code == 200

        response = client.post(
            "/search",
            json={"query": "Test question"}
        )

        assert response.status_code == 429

        user["id"] = 90002

        response = client.post(
            "/search",
            json={"query": "Test question"}
        )

        assert response.status_code == 200

    finally:

        app.dependency_overrides.pop(
            get_current_user,
            None
        )
