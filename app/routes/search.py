
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.semantic_search import search_similar_chunks
from app.services.llm import generate_answer

import traceback

router = APIRouter()


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=3)
    limit: int = Field(default=5, ge=1, le=20)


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

    except Exception as e:
        # Temporary debugging: print the actual error
        print("\n========== SEARCH API ERROR ==========")
        traceback.print_exc()
        print("======================================\n")

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
