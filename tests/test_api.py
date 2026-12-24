from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from main import app
from app.routes import documents, search

client = TestClient(app)


def pdf_bytes():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def test_home_and_health():
    assert client.get("/").status_code == 200
    assert "FinSight" in client.get("/").text
    assert client.get("/health").json()["status"] == "healthy"


def test_query_validation():
    assert client.post("/search", json={"query": "   "}).status_code == 422
    assert client.post("/search", json={"query": "valid", "limit": 21}).status_code == 422


def test_search_with_sources(monkeypatch):
    source = {"document_name": "sample.pdf", "page_number": 2,
              "chunk_text": "Annual revenue was 100.", "similarity": .91}
    monkeypatch.setattr(search, "search_similar_chunks", lambda query, limit: [source])
    monkeypatch.setattr(search, "generate_answer", lambda query, results: "Annual revenue was 100.")
    response = client.post("/search", json={"query": "What was annual revenue?"})
    assert response.status_code == 200
    assert response.json()["results"] == [source]
    assert response.json()["answer"] == "Annual revenue was 100."


def test_unavailable_search_does_not_expose_error(monkeypatch):
    def error(*args):
        raise RuntimeError("secret database credential")
    monkeypatch.setattr(search, "search_similar_chunks", error)
    response = client.post("/search", json={"query": "What was revenue?"})
    assert response.status_code == 503
    assert "secret" not in response.text


def test_mixed_upload_results(monkeypatch):
    monkeypatch.setattr(documents, "document_exists", lambda filename: False)
    monkeypatch.setattr(documents, "document_hash_exists", lambda fingerprint: False)
    def process(filename, content, fingerprint):
        return {"filename": filename, "status": "success", "saved_chunks": 2}
    monkeypatch.setattr(documents, "process_pdf", process)
    response = client.post("/documents/upload", files=[
        ("files", ("sample.pdf", pdf_bytes(), "application/pdf")),
        ("files", ("fake.pdf", b"not a PDF", "application/pdf")),
        ("files", ("sample.txt", b"text", "text/plain")),
    ])
    data = response.json()
    assert response.status_code == 200
    assert data["successful"] == 1 and data["failed"] == 2
    assert data["results"][1]["error"] == "The uploaded file is not a valid PDF."


def test_duplicate_upload(monkeypatch):
    monkeypatch.setattr(documents, "document_exists", lambda filename: False)
    monkeypatch.setattr(documents, "document_hash_exists", lambda fingerprint: True)
    response = client.post("/documents/upload", files={"files": ("duplicate.pdf", pdf_bytes(), "application/pdf")})
    assert response.json()["failed"] == 1
    assert "already been uploaded" in response.json()["results"][0]["error"]


def test_empty_pdf_not_indexed():
    from pytest import raises
    with raises(ValueError, match="No readable text"):
        documents.process_pdf("empty.pdf", pdf_bytes(), "hash")


def test_upload_unexpected_error_is_not_exposed(monkeypatch):
    def error(*args):
        raise RuntimeError("secret database credential")
    monkeypatch.setattr(documents, "document_exists", error)
    response = client.post("/documents/upload", files={"files": ("sample.pdf", pdf_bytes(), "application/pdf")})
    assert response.json()["failed"] == 1
    assert "secret" not in response.text
