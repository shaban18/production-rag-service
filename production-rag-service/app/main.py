
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from app.config import settings
from app.qa import LLMError
from app.routes import router
from app.schemas import HealthResponse

FRONTEND_INDEX = (
    Path(__file__).resolve().parent.parent / "frontend" / "index.html"
)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="A production-ready RAG API",
)

app.include_router(router)


@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError) -> JSONResponse:
    """Map any LLM failure, including bad configuration, to HTTP 503."""
    return JSONResponse(
        status_code=503,
        content={
            "detail": "The language model is unavailable, try again shortly"
        },
    )


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Check API health",
)
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
    )


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    if not FRONTEND_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Frontend not found")

    return FileResponse(FRONTEND_INDEX)
