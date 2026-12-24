
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.routes.search import router as search_router
from app.routes.documents import router as documents_router
from app.routes.auth import router as auth_router
from app.core.rate_limiter import limiter


app = FastAPI(
    title="FinSight AI",
    description="AI-powered financial document intelligence.",
    version="1.2.0"
)

app.state.limiter = limiter


@app.middleware("http")
async def security_headers(request: Request, call_next):

    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"

    response.headers["X-Frame-Options"] = "DENY"

    response.headers["Referrer-Policy"] = "no-referrer"

    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=()"
    )

    response.headers["Cache-Control"] = (
        "no-store, max-age=0"
    )

    response.headers["Pragma"] = "no-cache"

    if request.url.path not in (
        "/docs",
        "/redoc",
        "/docs/oauth2-redirect"
    ):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        )

    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):

    safe_errors = []

    for error in exc.errors():

        safe_errors.append({
            "loc": error.get("loc", []),
            "msg": "Invalid input.",
            "type": error.get("type", "validation_error")
        })

    return JSONResponse(
        status_code=422,
        content={"detail": safe_errors}
    )


app.mount(
    "/static",
    StaticFiles(directory="app/static"),
    name="static"
)


@app.get("/")
def home():

    return FileResponse("app/static/index.html")


@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "Financial AI Assistant"
    }


app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(search_router)
