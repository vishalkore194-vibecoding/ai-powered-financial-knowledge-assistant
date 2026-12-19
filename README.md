
# AI-Powered Financial Knowledge Assistant

An AI-powered financial knowledge assistant designed to help users upload financial documents and retrieve meaningful information through intelligent document processing.

## Project Overview

This project aims to build an enterprise-style financial knowledge assistant using Python, FastAPI, Retrieval-Augmented Generation (RAG), and Large Language Models.

The application will progressively support document ingestion, semantic search, and AI-powered question answering.

## Current Features

- FastAPI backend
- REST API endpoints
- Application health check
- PDF document upload
- PDF text extraction
- File size validation (10 MB)
- PDF format validation

## Technology Stack

| Category | Technology |
|---|---|
| Programming | Python |
| Backend | FastAPI |
| API Server | Uvicorn |
| PDF Processing | PyPDF |
| AI Framework | LangChain (planned) |
| LLM | OpenAI API (planned) |
| Database | PostgreSQL (planned) |
| Vector Search | PgVector (planned) |
| Cache | Redis (planned) |
| Containerization | Docker (planned) |
| Cloud | AWS (planned) |

## Project Structure

```text
financial-ai-assistant/
│
├── main.py
├── README.md
├── .gitignore
├── requirements.txt
└── venv/
```

Note: The virtual environment is local and excluded from Git.

## Installation

Clone the repository:

```bash
git clone https://github.com/vishalkore194-vibecoding/ai-powered-financial-knowledge-assistant.git
```

Navigate into the project:

```bash
cd ai-powered-financial-knowledge-assistant
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
uvicorn main:app --reload
```

## API Documentation

Once the server is running:

- Home: http://127.0.0.1:8000/
- Health Check: http://127.0.0.1:8000/health
- Swagger Documentation: http://127.0.0.1:8000/docs

## Development Roadmap

- [x] FastAPI application
- [x] Health check endpoint
- [x] PDF upload API
- [x] PDF text extraction
- [ ] LangChain integration
- [ ] OpenAI integration
- [ ] Document chunking
- [ ] Embedding generation
- [ ] PostgreSQL and PgVector integration
- [ ] RAG question-answering pipeline
- [ ] Redis caching
- [ ] Docker deployment
- [ ] AWS deployment

## Security

- Environment variables will be used for API credentials.
- Uploaded documents are not committed to Git.
- API keys and secrets must never be published.

## Project Status

Currently under active development.

## Author

Vishal Kore

GitHub: https://github.com/vishalkore194-vibecoding
