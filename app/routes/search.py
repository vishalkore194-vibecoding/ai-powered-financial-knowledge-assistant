
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.services.semantic_search import search_similar_chunks
from app.services.llm import generate_answer

import logging

logger = logging.getLogger(__name__)

router = APIRouter()


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=3)
    limit: int = Field(default=5, ge=1, le=20)

    @field_validator("query")
    @classmethod
    def validate_query(cls, value):
        value = value.strip()
        if not 3 <= len(value) <= 2000:
            raise ValueError("Query must contain 3–2000 characters.")
        return value


@router.post("/search")
def search_documents(request: SearchRequest):

    try:
        # Step 1: Search for relevant document chunks
        results = search_similar_chunks(
            request.query,
            request.limit
        )

        # Step 2: Generate an answer using Ollama
        answer = generate_answer(
            request.query,
            results
        )

        # Step 3: Return answer and source information
        return {
            "query": request.query,
            "answer": answer,
            "total_results": len(results),
            "results": results
        }

    except Exception:
        logger.exception("Search failed")
        raise HTTPException(
            status_code=503,
            detail="Search is temporarily unavailable. Check the database and local AI service."
        )
