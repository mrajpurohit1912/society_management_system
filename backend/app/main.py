import os
import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from sqlalchemy import text

# Ensure all SQLAlchemy models are imported for metadata registration
import app.authentication.models  # noqa
import app.complaints.models  # noqa
import app.notices.models  # noqa
import app.payments.models  # noqa
import app.societies.models  # noqa
import app.visitors.models  # noqa
from app.authentication.routes import router as auth_router
from app.complaints.routes import router as complaints_router
from app.core.config import settings
from app.core.database import Base, engine
from app.core.logging_config import setup_logging
from app.core.logging_context import clear_logging_context, set_logging_context
from app.notices.routes import router as notices_router
from app.payments.routes import router as payments_router
from app.platform.routes import router as platform_router
from app.societies.routes import router as societies_router
from app.visitors.routes import router as visitors_router

# Initialize structured logging
setup_logging(env=settings.ENV, log_level=settings.LOG_LEVEL)
logger = structlog.get_logger(__name__)


# OpenTelemetry Distributed Tracing Setup
otel_enabled = os.getenv("OTEL_ENABLED", "false").lower() == "true"
otel_provider: TracerProvider | None = None
if otel_enabled:
    otel_endpoint = os.getenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318/v1/traces"
    )
    resource = Resource.create({SERVICE_NAME: "society-backend"})
    otel_provider = TracerProvider(resource=resource)
    processor = BatchSpanProcessor(OTLPSpanExporter(endpoint=otel_endpoint))
    otel_provider.add_span_processor(processor)
    trace.set_tracer_provider(otel_provider)


@asynccontextmanager
async def lifespan(app_instance: FastAPI):
    """
    Application Lifespan Event:
    Initializes database schema synchronization on application startup.
    Formal DDL mutations are tracked via Alembic migrations.
    """
    if settings.ENV != "production":
        logger.info("startup.database_schema_sync_started")
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("startup.database_schema_sync_completed")
        except Exception as e:
            logger.exception("startup.database_schema_sync_failed", error=str(e))
    yield
    if otel_provider is not None:
        otel_provider.shutdown()


# Initialize modern FastAPI app with OpenAPI configurations & lifespan
app = FastAPI(
    title="Society Management System API",
    description="Enterprise API backend for society management and user authentication",
    version="1.0.0",
    lifespan=lifespan,
)

if otel_enabled:
    FastAPIInstrumentor.instrument_app(app, excluded_urls="/health,/metrics")
    SQLAlchemyInstrumentor().instrument(engine=engine.sync_engine)


@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    clear_logging_context()
    correlation_id = (
        request.headers.get("X-Correlation-ID")
        or request.headers.get("X-Request-ID")
        or str(uuid.uuid4())
    )
    client_ip = request.client.host if request.client else "unknown"
    set_logging_context(
        correlation_id=correlation_id,
        method=request.method,
        path=request.url.path,
        client_ip=client_ip,
    )

    logger.info("request.started", query_params=str(request.query_params))
    start_time = time.perf_counter()

    try:
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start_time) * 1000
        response.headers["X-Correlation-ID"] = correlation_id
        logger.info(
            "request.finished",
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
        )
        return response
    except Exception as exc:
        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.exception(
            "request.failed", error=str(exc), duration_ms=round(duration_ms, 2)
        )
        raise exc


origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:4200",
    "http://127.0.0.1:4200",
]

allowed_origins_env = settings.ALLOWED_ORIGINS
if allowed_origins_env:
    origins.extend(
        [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"^https:\/\/.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Feature Slices Routers
app.include_router(auth_router, prefix="/api/v1")
app.include_router(societies_router, prefix="/api/v1")
app.include_router(platform_router, prefix="/api/v1")
app.include_router(payments_router, prefix="/api/v1")
app.include_router(visitors_router, prefix="/api/v1")
app.include_router(complaints_router, prefix="/api/v1")
app.include_router(notices_router, prefix="/api/v1")


@app.get("/")
def read_root():
    return {"message": "Society Management System Backend is running."}


@app.get("/health", tags=["Health"])
async def health_check():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
