import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.analysis.embeddings import model_manager
from app.api import admin, analysis, auth, compare, reports, submissions, system
from app.core.config import get_settings
from app.core.logging import configure_logging

log = logging.getLogger(__name__)
UNPROCESSABLE = 422


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.services.analysis_runner import recover_interrupted

    try:
        recovered = recover_interrupted()
        if recovered:
            log.warning("Marked %d interrupted analyses as failed", recovered)
    except Exception as exc:  # database may be unavailable; /api/health reports it
        log.error("Startup recovery skipped: %s", exc)
    if app.state.warm_models:
        # Load the embedding model in the background so the first analysis does not pay for it.
        threading.Thread(target=model_manager.get_engine, daemon=True).start()
    yield


def create_app(warm_models: bool = True) -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
    app.state.warm_models = warm_models
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in exc.errors()]
        message = "; ".join(f"{e['field']}: {e['message']}" if e["field"] else e["message"] for e in errors)
        return JSONResponse(
            status_code=UNPROCESSABLE, content={"detail": message or "Invalid request.", "errors": errors}
        )

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        log.exception("Unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    for module in (auth, submissions, analysis, compare, reports, admin, system):
        app.include_router(module.router)
    return app


app = create_app()
