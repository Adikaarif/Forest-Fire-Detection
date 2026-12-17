import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import detections, events, health, metrics, model, settings
from backend.app.core.config import get_settings
from backend.app.core.logging_config import setup_logging
from backend.app.database.connection import init_db
from backend.app.services.model_service import get_model_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.api_key)
    logger.info("Backend starting di %s:%s", settings.host, settings.port)
    init_db()
    # Model dimuat satu kali untuk seluruh umur proses.
    get_model_service().load()
    yield
    # Persist kandidat terbaik bila backend dihentikan sebelum window event selesai.
    from backend.app.services.event_service import EventService

    EventService.flush_pending()
    logger.info("Backend stopped")


app = FastAPI(
    title="Forest Fire Detection API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(model.router, prefix="/api/v1")
app.include_router(detections.router, prefix="/api/v1")
app.include_router(metrics.router, prefix="/api/v1")
app.include_router(events.router, prefix="/api/v1")
app.include_router(settings.router, prefix="/api/v1")
