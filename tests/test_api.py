from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from main import app
from app.core.security import get_current_user
from app.routes import documents


client = TestClient(app)


@pytest.fixture(autouse=True)
def authenticated_user(monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: {
            "id": 12345,
            "email": "mock@example.com",
            "full_name": "Mock User",
            "is_active": True
        }
    )




@pytest.fixture
def valid_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)

    buffer = BytesIO()
    writer.write(buffer)

    return buffer.getvalue()


@pytest.fixture
def mock_storage(monkeypatch):
    filenames = set()
    hashes = set()

    def process_pdf(filename, content, file_hash, user_id):
        filenames.add(filename)
        hashes.add(file_hash)

        return {
            "filename": filename,
            "pages": 1,
            "total_chunks": 1,
            "saved_chunks": 1,
            "file_hash": file_hash,
            "status": "success"
        }

    monkeypatch.setattr(
        documents,
        "document_exists",
        lambda filename, user_id: filename in filenames
    )

    monkeypatch.setattr(
        documents,
        "document_hash_exists",
        lambda file_hash, user_id: file_hash in hashes
    )

    monkeypatch.setattr(
        documents,
        "process_pdf",
        process_pdf
    )


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_upload_invalid_file_format():
    response = client.post(
        "/documents/upload",
        files={
            "files": (
                "test.txt",
                b"Invalid file",
                "text/plain"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 0
    assert data["failed"] == 1
    assert "Only PDF files" in data["results"][0]["error"]


def test_upload_empty_pdf():
    response = client.post(
        "/documents/upload",
        files={
            "files": (
                "empty.pdf",
                b"",
                "application/pdf"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 0
    assert data["failed"] == 1
    assert "empty" in data["results"][0]["error"].lower()


def test_upload_without_file():
    response = client.post("/documents/upload")

    assert response.status_code == 422


def test_upload_oversized_pdf():
    oversized_content = b"A" * (10 * 1024 * 1024 + 1)

    response = client.post(
        "/documents/upload",
        files={
            "files": (
                "oversized.pdf",
                oversized_content,
                "application/pdf"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 0
    assert data["failed"] == 1
    assert "10 MB" in data["results"][0]["error"]


def test_upload_valid_pdf(valid_pdf, mock_storage):
    response = client.post(
        "/documents/upload",
        files={
            "files": (
                "valid.pdf",
                valid_pdf,
                "application/pdf"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 1
    assert data["failed"] == 0
    assert data["results"][0]["status"] == "success"
    assert data["results"][0]["saved_chunks"] == 1


def test_duplicate_filename(valid_pdf, mock_storage):
    for attempt in range(2):
        response = client.post(
            "/documents/upload",
            files={
                "files": (
                    "duplicate.pdf",
                    valid_pdf,
                    "application/pdf"
                )
            }
        )

        assert response.status_code == 200

        data = response.json()

        if attempt == 0:
            assert data["successful"] == 1
        else:
            assert data["failed"] == 1
            assert "filename" in data["results"][0]["error"].lower()


def test_duplicate_content(valid_pdf, mock_storage):
    first_response = client.post(
        "/documents/upload",
        files={
            "files": (
                "original.pdf",
                valid_pdf,
                "application/pdf"
            )
        }
    )

    assert first_response.json()["successful"] == 1

    second_response = client.post(
        "/documents/upload",
        files={
            "files": (
                "renamed.pdf",
                valid_pdf,
                "application/pdf"
            )
        }
    )

    assert second_response.status_code == 200

    data = second_response.json()

    assert data["failed"] == 1
    assert "already been uploaded" in data["results"][0]["error"]


def test_upload_multiple_files(valid_pdf, mock_storage):
    response = client.post(
        "/documents/upload",
        files=[
            (
                "files",
                ("valid.pdf", valid_pdf, "application/pdf")
            ),
            (
                "files",
                ("invalid.txt", b"Invalid", "text/plain")
            )
        ]
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_files"] == 2
    assert data["successful"] == 1
    assert data["failed"] == 1


def test_corrupted_pdf(monkeypatch):
    monkeypatch.setattr(
        documents,
        "document_exists",
        lambda filename, user_id: False
    )

    monkeypatch.setattr(
        documents,
        "document_hash_exists",
        lambda file_hash, user_id: False
    )

    response = client.post(
        "/documents/upload",
        files={
            "files": (
                f"{uuid4().hex}.pdf",
                b"This is not a valid PDF",
                "application/pdf"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["successful"] == 0
    assert data["failed"] == 1
    assert data["results"][0]["error"]


def test_pdf_without_readable_text(valid_pdf, monkeypatch):
    monkeypatch.setattr(
        documents,
        "document_exists",
        lambda filename, user_id: False
    )

    monkeypatch.setattr(
        documents,
        "document_hash_exists",
        lambda file_hash, user_id: False
    )

    response = client.post(
        "/documents/upload",
        files={
            "files": (
                "blank.pdf",
                valid_pdf,
                "application/pdf"
            )
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["failed"] == 1
    assert "No readable text" in data["results"][0]["error"]