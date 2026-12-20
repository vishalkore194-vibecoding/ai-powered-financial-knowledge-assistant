
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.semantic_search import search_similar_chunks

router = APIRouter()


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=3)
    limit: int = Field(default=5, ge=1, le=20)


@router.post("/search")
def search_documents(request: SearchRequest):
    try:
        results = search_similar_chunks(
            request.query,
            request.limit
        )

        return {
            "query": request.query,
            "total_results": len(results),
            "results": results
        }

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to search documents."
        )
