from app.routes.search import router as search_router
from fastapi import FastAPI
from app.routes.documents import router as documents_router

app = FastAPI(
    title="AI-Powered Financial Knowledge Assistant",
    description="An AI assistant for financial knowledge and document intelligence.",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to the Financial Knowledge Assistant!",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Financial AI Assistant"
    }


app.include_router(documents_router)
app.include_router(search_router)
