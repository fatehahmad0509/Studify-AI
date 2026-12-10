import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import cleanup_old_quotas, engine, init_db
from .gemini_service import AIContentError, AIServiceError
from .routes import auth_routes, coach_routes, flashcard_routes, profile_routes, quiz_routes, solver_routes, summary_routes

logger = logging.getLogger("studify")
settings = get_settings()


QUOTA_CLEANUP_INTERVAL = 6 * 60 * 60  # saniye


async def _quota_cleanup_loop():
    """Prevents old quota rows from piling up on long-running servers."""
    while True:
        await asyncio.sleep(QUOTA_CLEANUP_INTERVAL)
        try:
            await cleanup_old_quotas()
        except Exception:
            logger.exception("Quota cleanup failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables when the app starts
    await init_db()
    cleanup_task = asyncio.create_task(_quota_cleanup_loop())
    yield
    # Stop the background task and clean up connections when the app shuts down
    cleanup_task.cancel()
    await engine.dispose()


app = FastAPI(title="Studify API", lifespan=lifespan)

# CORS is disabled by default because the frontend is served from the same origin.
# If another origin is needed, allow it explicitly via the CORS_ORIGINS environment variable.
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,  # authentication uses the Authorization header
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)

# /docs and /redoc load Swagger UI/ReDoc assets from a CDN; a strict CSP breaks these pages.
DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.redoc.ly; "
    "worker-src blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
)
_DOCS_PATHS = ("/docs", "/redoc")


# Image limit is 5 MB; the multipart body is read before the handler runs, so the upper limit is enforced here.
MAX_BODY_BYTES = 6 * 1024 * 1024


@app.middleware("http")
async def limit_body_size(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        return JSONResponse(status_code=413, content={"detail": "Request body is too large."})
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    csp = DOCS_CSP if request.url.path in _DOCS_PATHS else CSP
    response.headers.setdefault("Content-Security-Policy", csp)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(AIContentError)
async def ai_content_error_handler(request: Request, exc: AIContentError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(AIServiceError)
async def ai_service_error_handler(request: Request, exc: AIServiceError):
    logger.warning("AI service error: %s (%r)", exc, exc.__cause__)
    return JSONResponse(
        status_code=502,
        content={"detail": "The AI cannot respond right now. Please try again. Your quota was not deducted."},
    )


# API Routes
app.include_router(auth_routes.router, prefix="/api/auth", tags=["Auth"])
app.include_router(flashcard_routes.router, prefix="/api/flashcards", tags=["Flashcards"])
app.include_router(solver_routes.router, prefix="/api/solver", tags=["Solver"])
app.include_router(summary_routes.router, prefix="/api/summary", tags=["Summary"])
app.include_router(quiz_routes.router, prefix="/api/quiz", tags=["Quiz"])
app.include_router(coach_routes.router, prefix="/api/coach", tags=["Coach"])
app.include_router(profile_routes.router, prefix="/api/profile", tags=["Profile"])


@app.get("/api/health")
@app.head("/api/health")
async def health_check():
    return {"status": "ok", "app": "Studify"}


# Frontend static files mount
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
