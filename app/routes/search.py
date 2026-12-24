
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from app.core.rate_limiter import limit_user
from pydantic import BaseModel, Field

from app.core.security import get_current_user
from app.services.semantic_search import search_similar_chunks
from app.services.llm import generate_answer


router = APIRouter()

logger = logging.getLogger(__name__)


class SearchRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=3,
        max_length=2000
    )

    limit: int = Field(
        default=5,
        ge=1,
        le=20
    )


@router.post("/search")
def search_documents(
    request: SearchRequest,
    http_request: Request,
    current_user=Depends(get_current_user)
):
    limit_user(http_request, 'search', current_user['id'], 10)

    try:
        results = search_similar_chunks(
            request.query,
            request.limit,
            user_id=current_user["id"]
        )

        answer = generate_answer(
            request.query,
            results
        )

        return {
            "query": request.query,
            "answer": answer,
            "total_results": len(results),
            "results": results
        }

    except Exception:
        logger.exception("Search operation failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to complete the search. Please try again."
        )
