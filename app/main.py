"""FastAPI application factory and ASGI entry point."""

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.health import router as health_router
from app.api.ecosystem import router as ecosystem_router
from app.api.flows import router as flows_router
from app.api.security import router as security_router
from app.api.gateway import router as gateway_router
from app.api.compliance import router as compliance_router
from app.api.monitoring import router as monitoring_router
from app.core.config import PROJECT_ROOT, settings
from app.core.logging_config import configure_logging
from app.database.database import SessionLocal, initialize_database
from app.services.gateway import _counters, _lock
from app.services.monitoring import monitor
from app.services.privacy import seed_register
from app.web.routes import router as web_router


configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize registered database metadata and log application lifecycle."""

    initialize_database()
    with SessionLocal() as database:
        seed_register(database)
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)
    yield
    logger.info("Stopping %s", settings.app_name)


def create_app() -> FastAPI:
    """Build and configure the ASGI application."""

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Academic prototype; all business systems are simulated.",
        lifespan=lifespan,
    )
    application.mount(
        "/static",
        StaticFiles(directory=str(PROJECT_ROOT / "app" / "static")),
        name="static",
    )
    application.include_router(health_router)
    application.include_router(security_router)
    application.include_router(gateway_router)
    application.include_router(compliance_router)
    application.include_router(monitoring_router)
    application.include_router(ecosystem_router)
    application.include_router(flows_router)
    application.include_router(web_router)

    @application.middleware("http")
    async def gateway_observability(request: Request, call_next):
        request_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.state.correlation_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("request_failed correlation_id=%s path=%s", request_id, request.url.path)
            raise
        response.headers["X-Correlation-ID"] = request_id
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        partner_id = getattr(request.state, "partner_id", None)
        monitor.request(response.status_code, duration_ms, partner_id, request.url.path)
        if not request.headers.get("X-Simulation-Run-ID"):
            logger.info(
                "gateway_request correlation_id=%s partner_id=%s method=%s "
                "path=%s status=%s duration_ms=%s",
                request_id,
                partner_id or "-",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        with _lock:
            _counters["http_requests_total"] += 1
            if response.status_code >= 400 and response.status_code != 429:
                _counters["requests_rejected"] += 1
        return response

    @application.exception_handler(RequestValidationError)
    async def quote_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Slide 7 uses HTTP 400 for invalid QuoteRequest bodies."""

        error_types = {error.get("type") for error in exc.errors()}
        business_quote_errors = {"literal_error", "missing", "extra_forbidden"}
        status_code = (
            400
            if request.url.path == "/quotes/auto" and error_types.issubset(business_quote_errors)
            else 422
        )
        # Validation details are useful to API clients, but Pydantic's original
        # errors may include submitted values. Never echo those into responses.
        details = [
            {key: error[key] for key in ("loc", "msg", "type") if key in error}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=status_code, content=jsonable_encoder({"detail": details}))

    @application.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        """Log unexpected errors internally and return a safe JSON response."""

        request_id = getattr(request.state, "correlation_id", "-")
        logger.exception("unhandled_error correlation_id=%s path=%s", request_id, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return application


app = create_app()
