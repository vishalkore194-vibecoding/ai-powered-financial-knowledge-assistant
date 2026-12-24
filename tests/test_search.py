
import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from main import app
from app.core.security import get_current_user
from app.routes import search
from app.services import llm, semantic_search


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
def sample_results():
    return [
        {
            "document_name": "finance.pdf",
            "page_number": 1,
            "chunk_text": "Financial planning helps manage income.",
            "similarity": 0.92
        }
    ]


# ==========================================
# SEARCH API TESTS
# ==========================================

def test_search_success(monkeypatch, sample_results):
    mock_search = MagicMock(return_value=sample_results)
    mock_answer = MagicMock(return_value="Financial planning helps manage income.")

    monkeypatch.setattr(search, "search_similar_chunks", mock_search)
    monkeypatch.setattr(search, "generate_answer", mock_answer)

    response = client.post(
        "/search",
        json={"query": "Financial planning", "limit": 5}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["query"] == "Financial planning"
    assert data["total_results"] == 1
    assert data["results"] == sample_results
    assert data["answer"] == mock_answer.return_value

    mock_search.assert_called_once_with("Financial planning", 5, user_id=12345)
    mock_answer.assert_called_once_with("Financial planning", sample_results)


def test_search_no_results(monkeypatch):
    monkeypatch.setattr(
        search,
        "search_similar_chunks",
        lambda query, limit, *, user_id: []
    )

    response = client.post(
        "/search",
        json={"query": "Unknown topic"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_results"] == 0
    assert data["results"] == []
    assert "couldn't find" in data["answer"]


@pytest.mark.parametrize(
    "payload",
    [
        {"query": ""},
        {"query": "AI"},
        {},
        {"query": "Financial planning", "limit": 0},
        {"query": "Financial planning", "limit": 21},
        {"query": "Financial planning", "limit": -1}
    ]
)
def test_invalid_search_requests(payload):
    response = client.post("/search", json=payload)

    assert response.status_code == 422


def test_search_default_limit(monkeypatch):
    mock_search = MagicMock(return_value=[])

    monkeypatch.setattr(
        search,
        "search_similar_chunks",
        mock_search
    )

    response = client.post(
        "/search",
        json={"query": "Financial planning"}
    )

    assert response.status_code == 200

    mock_search.assert_called_once_with(
        "Financial planning",
        5,
        user_id=12345
    )


def test_search_database_failure(monkeypatch):
    mock_search = MagicMock(
        side_effect=RuntimeError("Database unavailable")
    )

    monkeypatch.setattr(
        search,
        "search_similar_chunks",
        mock_search
    )

    response = client.post(
        "/search",
        json={"query": "Financial planning"}
    )

    assert response.status_code == 500


def test_search_llm_failure(monkeypatch, sample_results):
    monkeypatch.setattr(
        search,
        "search_similar_chunks",
        lambda query, limit, *, user_id: sample_results
    )

    monkeypatch.setattr(
        search,
        "generate_answer",
        MagicMock(side_effect=RuntimeError("Ollama unavailable"))
    )

    response = client.post(
        "/search",
        json={"query": "Financial planning"}
    )

    assert response.status_code == 500


# ==========================================
# SEMANTIC SEARCH TESTS
# ==========================================

def test_semantic_search(monkeypatch):
    embedding = [0.1] * 384

    mock_embeddings = MagicMock(
        return_value=[embedding]
    )

    mock_connection = MagicMock()
    connection = mock_connection.return_value.__enter__.return_value
    cursor = connection.cursor.return_value.__enter__.return_value

    cursor.fetchall.return_value = [
        (
            "finance.pdf",
            2,
            "Financial planning information.",
            0.923456
        )
    ]

    monkeypatch.setattr(
        semantic_search,
        "generate_embeddings",
        mock_embeddings
    )

    monkeypatch.setattr(
        semantic_search,
        "get_database_connection",
        mock_connection
    )

    results = semantic_search.search_similar_chunks(
        "Financial planning",
        limit=5,
        user_id=12345
    )

    assert len(results) == 1
    assert results[0]["document_name"] == "finance.pdf"
    assert results[0]["page_number"] == 2
    assert results[0]["similarity"] == 0.9235

    mock_embeddings.assert_called_once_with(
        ["Financial planning"]
    )

    parameters = cursor.execute.call_args.args[1]

    assert parameters[1] == "financial planning"
    assert parameters[2] == 12345
    assert parameters[3] == 0.45
    assert parameters[4] == 5


# ==========================================
# LLM ANSWER TESTS
# ==========================================

def test_llm_no_results():
    answer = llm.generate_answer(
        "What is financial planning?",
        []
    )

    assert "couldn't find relevant information" in answer


def test_normalize_text():
    assert llm.normalize_text(
        "Financial   planning\n\n information"
    ) == "Financial planning information"


@pytest.mark.parametrize(
    "query",
    [
        "How is AGI calculated?",
        "Calculate taxable income",
        "What is the formula for interest?"
    ]
)
def test_calculation_detection(query):
    assert llm.is_calculation_question(query) is True


def test_non_calculation_detection():
    assert llm.is_calculation_question(
        "What is financial planning?"
    ) is False


def test_adjusted_gross_income():
    results = [
        {
            "document_name": "f1040.pdf",
            "page_number": 1,
            "chunk_text": (
                "Subtract line 10 from line 9. "
                "This is your adjusted gross income."
            )
        }
    ]

    answer = llm.generate_answer(
        "How is AGI calculated?",
        results
    )

    assert "subtracting line 10 from line 9" in answer
    assert "f1040.pdf, page 1" in answer


def test_taxable_income():
    results = [
        {
            "document_name": "f1040.pdf",
            "page_number": 2,
            "chunk_text": (
                "Subtract line 14 from line 11b. "
                "This is your taxable income."
            )
        }
    ]

    answer = llm.generate_answer(
        "How is taxable income calculated?",
        results
    )

    assert "line 14 from line 11b" in answer
    assert "f1040.pdf, page 2" in answer


def test_standard_deduction():
    results = [
        {
            "document_name": "f1040.pdf",
            "page_number": 2,
            "chunk_text": (
                "12e Standard deduction or itemized deductions."
            )
        }
    ]

    answer = llm.generate_answer(
        "How is standard deduction calculated?",
        results
    )

    assert "line 12e" in answer
    assert "does not provide" in answer


def test_simple_interest():
    results = [
        {
            "document_name": "interest.pdf",
            "page_number": 1,
            "chunk_text": (
                "Simple interest. "
                "Interest = Principal x Annual Rate x Time. "
                "Principal 10,000 at 5% for 2 years "
                "gives interest of 1,000."
            )
        }
    ]

    answer = llm.generate_answer(
        "How is simple interest calculated?",
        results
    )

    assert "Formula:" in answer
    assert "1,000" in answer
    assert "interest.pdf, page 1" in answer


def test_unverified_formula(sample_results):
    answer = llm.generate_answer(
        "Calculate compound interest",
        sample_results
    )

    assert "couldn't verify" in answer
    assert "finance.pdf, page 1" in answer


def test_retrieved_sources_deduplication(sample_results):
    results = sample_results + sample_results

    sources = llm.get_retrieved_sources(results)

    assert sources == "finance.pdf, page 1"


def test_ollama_response(monkeypatch, sample_results):
    mock_urlopen = MagicMock()

    mock_response = mock_urlopen.return_value.__enter__.return_value

    mock_response.read.return_value = json.dumps(
        {
            "message": {
                "content": "Financial planning helps manage income."
            }
        }
    ).encode("utf-8")

    monkeypatch.setattr(
        llm,
        "urlopen",
        mock_urlopen
    )

    answer = llm.generate_answer(
        "What is financial planning?",
        sample_results
    )

    assert answer == "Financial planning helps manage income."

    request = mock_urlopen.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload["model"] == llm.MODEL_NAME
    assert payload["stream"] is False
    assert "finance.pdf" in payload["messages"][0]["content"]
    assert "Financial planning" in payload["messages"][0]["content"]


def test_ollama_connection_failure(monkeypatch, sample_results):
    monkeypatch.setattr(
        llm,
        "urlopen",
        MagicMock(side_effect=ConnectionError("Connection refused"))
    )

    with pytest.raises(RuntimeError, match="Ollama error"):
        llm.generate_answer(
            "What is financial planning?",
            sample_results
        )
