import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, auth, health, phase2
from app.core.config import settings
from app.database.base import Base
from app.database.session import engine
from app.models import user as user_models

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("epl_statline")

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(health.router)
app.include_router(admin.router, prefix="/api/v1")
app.include_router(phase2.router, prefix="/api/v1")


@app.on_event("startup")
def startup() -> None:
    logger.info("Starting EPL STATLINE")


@app.get("/health")
def health():
    return {"status": "ok", "service": "EPL STATLINE"}