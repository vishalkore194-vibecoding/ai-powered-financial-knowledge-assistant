# FinSight AI

### AI-Powered Financial Knowledge Assistant

![Python](https://img.shields.io/badge/Python-3.14-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-336791)
![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED)
![Tests](https://img.shields.io/badge/Tests-94-green)
![CI](https://github.com/vishalkore194-vibecoding/ai-powered-financial-knowledge-assistant/actions/workflows/ci.yml/badge.svg)

## Overview

FinSight AI is a full-stack financial document intelligence
platform powered by Retrieval-Augmented Generation (RAG).

Users can securely upload financial PDF documents, ask
natural-language questions, and receive document-grounded
answers with source references.

The platform uses locally hosted language models and does
not require a paid LLM API key.

## Key Features

- AI-powered financial document analysis
- Multi-document PDF ingestion
- Hybrid semantic and keyword retrieval
- Vector embeddings and similarity search
- Document-grounded answers with page references
- JWT-based authentication
- Argon2 password hashing
- User-level document isolation
- API rate limiting
- Duplicate document detection
- Transaction-safe document storage
- Interactive web dashboard
- Docker Compose orchestration
- Automated testing and continuous integration

## System Architecture

```mermaid
flowchart TD
    A[Web Dashboard] --> B[FastAPI Backend]
    B --> C[JWT Authentication]
    C --> D[PDF Processing]
    C --> E[Hybrid Retrieval]
    D --> F[Text Chunking]
    F --> G[Sentence Transformers]
    G --> H[(PostgreSQL + PgVector)]
    E --> H
    H --> I[Retrieved Context]
    I --> J[Ollama Local LLM]
    J --> K[Answer with Sources]
    K --> A
```

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.14 |
| Backend | FastAPI |
| Database | PostgreSQL |
| Vector Database | PgVector |
| Embeddings | all-MiniLM-L6-v2 |
| Language Model | Qwen2.5 1.5B |
| Model Runtime | Ollama |
| PDF Processing | PyPDF |
| Authentication | JWT |
| Password Security | Argon2 |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |
| Containerization | Docker and Docker Compose |
| Continuous Integration | GitHub Actions |

## RAG Workflow

1. Authenticate the user.
2. Upload and validate financial PDF documents.
3. Extract text with page metadata.
4. Split text into manageable chunks.
5. Generate 384-dimensional vector embeddings.
6. Store embeddings in PostgreSQL using PgVector.
7. Retrieve relevant chunks using hybrid search.
8. Generate answers using retrieved document context.
9. Return answers with document and page references.

## Project Structure

```text
financial-ai-assistant/
|-- app/
|   |-- core/
|   |   |-- database.py
|   |   |-- security.py
|   |   |-- rate_limiter.py
|   |-- routes/
|   |   |-- auth.py
|   |   |-- documents.py
|   |   |-- search.py
|   |-- services/
|   |   |-- chunking.py
|   |   |-- embeddings.py
|   |   |-- vector_store.py
|   |   |-- semantic_search.py
|   |   |-- llm.py
|   |-- static/
|       |-- index.html
|-- migrations/
|-- tests/
|-- .github/workflows/
|-- .dockerignore
|-- .gitignore
|-- .env.example
|-- Dockerfile
|-- docker-compose.yml
|-- requirements-docker.txt
|-- pytest.ini
|-- main.py
|-- README.md
```

## Getting Started

### Prerequisites

- Git
- Docker Desktop or Docker Engine
- Docker Compose
- Python for generating local configuration
- Internet access for initial dependency and model downloads

### Clone Repository

```bash
git clone https://github.com/vishalkore194-vibecoding/ai-powered-financial-knowledge-assistant.git
cd ai-powered-financial-knowledge-assistant
```

### Configure Environment

Create a `.env.docker` file using `.env.example`.

Generate independent, strong secrets for the database
password and JWT signing key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Run the command separately for each secret.

Example configuration:

```env
POSTGRES_DB=financial_ai_assistant
POSTGRES_USER=finsight
POSTGRES_PASSWORD=replace_with_generated_password
JWT_SECRET_KEY=replace_with_generated_secret
OLLAMA_MODEL=qwen2.5:1.5b
```

Never commit actual credentials.

### Start Application

```bash
docker compose --env-file .env.docker up -d --build
```

The initial setup downloads dependencies and the local
language model.

### Access Application

- Dashboard: http://localhost:8001
- Swagger API: http://localhost:8001/docs
- ReDoc: http://localhost:8001/redoc
- Health Check: http://localhost:8001/health

### Stop Application

```bash
docker compose --env-file .env.docker down
```

Database and model volumes are preserved.

## API Endpoints

| Method | Endpoint | Authentication |
|---|---|---|
| GET | /health | No |
| POST | /auth/register | No |
| POST | /auth/login | No |
| GET | /auth/me | Yes |
| POST | /documents/upload | Yes |
| GET | /documents | Yes |
| DELETE | /documents/{filename} | Yes |
| POST | /search | Yes |

## Security Architecture

- Argon2 password hashing
- Time-limited JWT access tokens
- Authenticated document operations
- User-scoped database queries
- Parameterized SQL queries
- API rate limiting
- File type and size validation
- Duplicate file detection
- HTTP security headers
- Sanitized validation responses
- Environment-based secret management
- Non-root Docker application user
- Secret exclusion from Docker build context

## Automated Testing

The project includes 94 automated tests covering:

- Authentication and authorization
- API validation
- Document processing
- Text chunking
- Semantic and hybrid retrieval
- Concurrent document uploads
- User data isolation
- Rate limiting
- Security headers
- LLM response generation

Run tests using an isolated, migrated test database and
test-only environment configuration:

```bash
python -m pytest -q
```

## Continuous Integration

GitHub Actions automatically performs:

1. Repository checkout
2. Python environment configuration
3. PostgreSQL and PgVector initialization
4. Dependency installation
5. Database migration execution
6. Automated test execution
7. Test artifact publication

## Use Cases

- Financial knowledge management
- Financial document question answering
- Internal banking knowledge assistants
- Financial policy retrieval
- Enterprise document intelligence prototypes

## Current Limitations

- Scanned PDFs require OCR support, which is not implemented.
- Small local language models may produce inaccurate answers.
- Hybrid retrieval uses a heuristic ranking strategy.
- Rate limiting uses in-memory storage by default.
- Logout does not revoke previously issued JWTs.
- The health endpoint checks application liveness.
- Production deployment requires additional security hardening.

This application is a portfolio project and is not intended
to provide professional financial advice.

## Future Enhancements

- OCR-based document extraction
- Redis-backed distributed rate limiting
- Advanced vector indexing and reranking
- Streaming AI responses
- Refresh tokens and token revocation
- Monitoring and observability
- Cloud deployment
- Automated deployment pipelines

## Author

**Vishal Kore**

Python Developer | Backend Engineering | Generative AI

GitHub: https://github.com/vishalkore194-vibecoding

## Project Status

Core application implemented, containerized and tested.
Continuous integration configured. Cloud deployment pending.
