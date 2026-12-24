# FinSight AI — Financial Knowledge Assistant

A local retrieval-augmented generation (RAG) demo for exploring financial PDFs. Upload text-based documents, ask questions in plain English, and inspect the retrieved pages that support the answer.

## Working features

- FastAPI backend and browser-based chat interface
- Multiple PDF uploads with format and size checks (10 MB per file), SHA-256 duplicate detection, and transaction-safe storage
- Page-aware extraction, chunking and 384-dimensional sentence-transformer embeddings
- PostgreSQL + pgvector cosine similarity search
- Local Ollama model (`qwen2.5:1.5b` by default) for document-grounded Q&A
- Source filenames, page numbers, similarity scores and retrieved text
- Calculation-question checks that decline unsupported formulas
- Document listing/deletion, API docs, and automated tests

This is a local portfolio/demo application, not a production banking application. It does not implement user authentication, authorization, tenancy, or production deployment. Keep it on localhost, use public or synthetic documents, and independently verify financial answers. Scanned/image-only and encrypted PDFs are not supported.

## Architecture

```text
Browser → FastAPI → PyPDF extraction → page-aware chunks
                                     → MiniLM embeddings → PostgreSQL/pgvector
Question → query embedding → similarity search → retrieved pages → Ollama
Browser ← answer + source pages ← FastAPI
```

## Quick start (Windows PowerShell)

Requirements: Python 3.12, PostgreSQL 16 with pgvector, and Ollama. Docker Desktop is optional; use an existing PostgreSQL instance instead if you already have one.

```powershell
git clone https://github.com/vishalkore194-vibecoding/ai-powered-financial-knowledge-assistant.git
cd ai-powered-financial-knowledge-assistant
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**Database option A: Docker (fresh local database).**

If port 5432 isn't already in use:

```powershell
docker compose up -d database
docker compose ps
```

The first container startup applies `db/schema.sql`. The example connection URL in `.env` works with this local development container. Compose stores data in a persistent volume. Do not use the example password outside localhost.

**Database option B: existing PostgreSQL/pgAdmin.**

Create a dedicated development database, enable pgvector, and run `db/schema.sql` in its Query Tool (or through `psql`). Set `DATABASE_URL` in `.env` to the correct connection URI. If upgrading an existing database, review its column types first; the setup SQL is for fresh databases and does not migrate or delete existing data.

**Local model.**

Start Ollama and pull the default model:

```powershell
ollama pull qwen2.5:1.5b
```

If Ollama isn't running, start the Ollama application or run `ollama serve` in another terminal. The first embedding request may download the MiniLM model and take longer. The model then runs locally.

**Run the application.**

```powershell
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000, upload a public text-based PDF, then ask a question whose answer appears in the PDF. API docs: http://127.0.0.1:8000/docs.

For Linux/macOS, use `source venv/bin/activate` and `cp .env.example .env` in place of the PowerShell commands.

## APIs

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Chat interface |
| GET | `/health` | App liveness |
| POST | `/documents/upload` | Multipart `files` (up to 10 PDFs per request) |
| GET | `/documents` | List indexed documents |
| DELETE | `/documents/{filename}` | Remove all indexed chunks of a document |
| POST | `/search` | JSON `{"query":"What is the annual revenue?","limit":5}` |

## Automated tests

```powershell
python -m pytest -q
```

The unit and mocked API tests cover chunking, page references, upload validation, duplicate responses, search results, and error handling. They do not require Ollama, a live database or downloading models.

To run the concurrency integration test, create a **separate disposable pgvector database**, apply the schema, and set `TEST_DATABASE_URL` to its URI. Do not point it at a production or personal database. CI provisions a disposable database for the test.

## Project structure

```text
app/
  core/database.py
  routes/documents.py, search.py
  services/chunking.py, embeddings.py, vector_store.py,
           semantic_search.py, llm.py
  static/index.html
db/schema.sql
tests/
main.py
compose.yaml
requirements.txt
```

## Next milestones

For a production-ready service: authentication and per-user document access, robust ingestion for scanned PDFs, generalized answer evaluation and citation validation, rate limits, monitoring, deployment and a review of data handling. These are not claimed as implemented.

## Author

Vishal Kore · [GitHub](https://github.com/vishalkore194-vibecoding)
