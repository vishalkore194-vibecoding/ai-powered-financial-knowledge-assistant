
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routes.search import router as search_router
from app.routes.documents import router as documents_router

app = FastAPI(
    title="AI-Powered Financial Knowledge Assistant",
    description="An AI assistant for financial knowledge and document intelligence.",
    version="1.0.0"
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
def home():
    return FileResponse("app/static/index.html")


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Financial AI Assistant"
    }


app.include_router(documents_router)
app.include_router(search_router)