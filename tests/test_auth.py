
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from main import app
from app.core import security
from app.core.database import get_database_connection


client = TestClient(app)

TEST_PASSWORD = "FinSight-Test-Password-2026!"


@pytest.fixture
def test_user():
    email = f"test_{uuid4().hex}@example.com"

    user = {
        "full_name": "FinSight Test User",
        "email": email,
        "password": TEST_PASSWORD
    }

    try:
        yield user

    finally:
        with get_database_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "DELETE FROM users WHERE email = %s",
                    (email,)
                )


@pytest.fixture
def registered_user(test_user):
    response = client.post(
        "/auth/register",
        json=test_user
    )

    assert response.status_code == 201

    return {
        **test_user,
        "id": response.json()["user"]["id"]
    }


@pytest.fixture
def access_token(registered_user):
    response = client.post(
        "/auth/login",
        data={
            "username": registered_user["email"],
            "password": registered_user["password"]
        }
    )

    assert response.status_code == 200

    return response.json()["access_token"]


# ==========================================
# PASSWORD SECURITY
# ==========================================

def test_password_hashing():
    hashed = security.hash_password(TEST_PASSWORD)

    assert hashed != TEST_PASSWORD
    assert hashed.startswith("$argon2id$")
    assert security.verify_password(TEST_PASSWORD, hashed)


def test_incorrect_password():
    hashed = security.hash_password(TEST_PASSWORD)

    assert not security.verify_password(
        "IncorrectPassword123!",
        hashed
    )


def test_password_hashes_use_unique_salts():
    first = security.hash_password(TEST_PASSWORD)
    second = security.hash_password(TEST_PASSWORD)

    assert first != second


# ==========================================
# REGISTRATION
# ==========================================

def test_register_user(test_user):
    response = client.post(
        "/auth/register",
        json=test_user
    )

    assert response.status_code == 201

    data = response.json()

    assert data["user"]["email"] == test_user["email"]
    assert data["user"]["full_name"] == test_user["full_name"]
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]


def test_duplicate_registration(registered_user):
    response = client.post(
        "/auth/register",
        json=registered_user
    )

    assert response.status_code == 409


def test_invalid_email(test_user):
    payload = {
        **test_user,
        "email": "invalid-email"
    }

    response = client.post(
        "/auth/register",
        json=payload
    )

    assert response.status_code == 422


def test_weak_password(test_user):
    payload = {
        **test_user,
        "password": "123"
    }

    response = client.post(
        "/auth/register",
        json=payload
    )

    assert response.status_code == 422


def test_invalid_full_name(test_user):
    payload = {
        **test_user,
        "full_name": " "
    }

    response = client.post(
        "/auth/register",
        json=payload
    )

    assert response.status_code == 422


def test_password_is_hashed_in_database(registered_user):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT password_hash
                FROM users
                WHERE email = %s
                """,
                (registered_user["email"],)
            )

            stored_hash = cursor.fetchone()[0]

    assert stored_hash != TEST_PASSWORD
    assert stored_hash.startswith("$argon2id$")

    assert security.verify_password(
        TEST_PASSWORD,
        stored_hash
    )


# ==========================================
# LOGIN
# ==========================================

def test_login_success(registered_user):
    response = client.post(
        "/auth/login",
        data={
            "username": registered_user["email"],
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"


def test_login_wrong_password(registered_user):
    response = client.post(
        "/auth/login",
        data={
            "username": registered_user["email"],
            "password": "WrongPassword123!"
        }
    )

    assert response.status_code == 401


def test_login_unknown_user():
    response = client.post(
        "/auth/login",
        data={
            "username": f"unknown_{uuid4().hex}@example.com",
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 401


def test_inactive_user_login(registered_user):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE users
                SET is_active = FALSE
                WHERE id = %s
                """,
                (registered_user["id"],)
            )

    response = client.post(
        "/auth/login",
        data={
            "username": registered_user["email"],
            "password": TEST_PASSWORD
        }
    )

    assert response.status_code == 401


# ==========================================
# JWT SECURITY
# ==========================================

def test_jwt_claims(registered_user, access_token):
    payload = jwt.decode(
        access_token,
        security.SECRET_KEY,
        algorithms=[security.ALGORITHM]
    )

    assert payload["sub"] == str(registered_user["id"])
    assert payload["type"] == "access"
    assert "iat" in payload
    assert "exp" in payload

    assert payload["exp"] - payload["iat"] == (
        security.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )


def test_profile_with_valid_token(
    registered_user,
    access_token
):
    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == registered_user["id"]
    assert data["email"] == registered_user["email"]
    assert "password_hash" not in data


def test_profile_without_token():
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_profile_with_invalid_token():
    response = client.get(
        "/auth/me",
        headers={
            "Authorization": "Bearer invalid-token"
        }
    )

    assert response.status_code == 401


def test_expired_token(registered_user):
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": str(registered_user["id"]),
            "type": "access",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1)
        },
        security.SECRET_KEY,
        algorithm=security.ALGORITHM
    )

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_token_with_wrong_signature(registered_user):
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": str(registered_user["id"]),
            "type": "access",
            "iat": now,
            "exp": now + timedelta(minutes=30)
        },
        "incorrect-signing-key-for-testing-only",
        algorithm=security.ALGORITHM
    )

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    assert response.status_code == 401


def test_inactive_user_token(
    registered_user,
    access_token
):
    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE users
                SET is_active = FALSE
                WHERE id = %s
                """,
                (registered_user["id"],)
            )

    response = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {access_token}"
        }
    )

    assert response.status_code == 401
