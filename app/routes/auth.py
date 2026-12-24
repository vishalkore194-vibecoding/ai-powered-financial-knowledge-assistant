
from fastapi import APIRouter, Depends, HTTPException, Request
from app.core.rate_limiter import limit_ip
from fastapi.security import OAuth2PasswordRequestForm
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, EmailStr, Field

from app.core.database import get_database_connection
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

DUMMY_PASSWORD_HASH = hash_password(
    "dummy-password-not-used-by-any-account"
)


class RegisterRequest(BaseModel):
    full_name: str = Field(
        min_length=2,
        max_length=100
    )

    email: EmailStr

    password: str = Field(
        min_length=12,
        max_length=128
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/register", status_code=201)
def register_user(request: RegisterRequest, http_request: Request):
    limit_ip(http_request, 'register', 3)


    email = request.email.lower().strip()
    full_name = request.full_name.strip()

    if len(full_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Invalid full name."
        )

    hashed_password = hash_password(request.password)

    try:
        with get_database_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users
                    (email, full_name, password_hash)
                    VALUES (%s, %s, %s)
                    RETURNING id, email, full_name
                    """,
                    (email, full_name, hashed_password)
                )

                user = cursor.fetchone()

    except UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered."
        )

    return {
        "message": "Registration successful.",
        "user": {
            "id": user[0],
            "email": user[1],
            "full_name": user[2]
        }
    }


@router.post("/login", response_model=TokenResponse)
def login_user(
    http_request: Request,
    form_data: OAuth2PasswordRequestForm = Depends()
):
    limit_ip(http_request, 'login', 5)


    email = form_data.username.lower().strip()

    if len(form_data.password) > 128:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    with get_database_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, password_hash, is_active
                FROM users
                WHERE email = %s
                """,
                (email,)
            )

            user = cursor.fetchone()

    stored_hash = user[1] if user else DUMMY_PASSWORD_HASH

    valid_password = verify_password(
        form_data.password,
        stored_hash
    )

    if not user or not valid_password or not user[2]:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return {
        "access_token": create_access_token(user[0]),
        "token_type": "bearer"
    }


@router.get("/me")
def get_profile(
    current_user=Depends(get_current_user)
):
    return current_user
