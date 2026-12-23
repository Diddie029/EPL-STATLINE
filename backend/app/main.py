import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import JSONResponse

from app.api.routes import (
    admin,
    admin_analytics,
    admin_backups,
    admin_data,
    admin_developer,
    admin_incidents,
    admin_monitoring,
    admin_security,
    admin_settings,
    auth,
    health,
    notifications,
    phase2,
    public_dashboard,
    sync,
)
from app.core.config import settings
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.admin_center import PlatformSetting, RequestLog
from app.models import user as user_models
from app.tasks.sync_jobs import start_sync_scheduler, stop_sync_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("epl_statline")

app = FastAPI(title=settings.app_name, version="0.1.0")
app.state.maintenance_mode = False


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = str(uuid4())
    request.state.request_id = request_id
    started_at = perf_counter()
    status_code = 500
    try:
        path = request.url.path
        is_admin_route = path.startswith("/api/v1/admin")
        allowed_during_maintenance = path in {
            "/health",
            "/api/v1/health",
            "/api/v1/auth/login",
            "/api/v1/auth/me",
            "/openapi.json",
        } or is_admin_route
        if app.state.maintenance_mode and path.startswith("/api/v1/") and not allowed_during_maintenance:
            response = JSONResponse(
                status_code=503,
                content={"detail": "The platform is temporarily in maintenance mode"},
            )
        else:
            response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        if request.url.path not in {"/health", "/api/v1/health"}:
            db = SessionLocal()
            try:
                db.add(
                    RequestLog(
                        request_id=request_id,
                        method=request.method,
                        path=request.url.path,
                        status_code=status_code,
                        duration_ms=max(int((perf_counter() - started_at) * 1000), 0),
                        user_id=getattr(request.state, "user_id", None),
                        ip_address=request.client.host if request.client else None,
                    )
                )
                db.commit()
            except SQLAlchemyError:
                db.rollback()
                logger.exception("Could not persist request log request_id=%s", request_id)
            finally:
                db.close()


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(health.router)
app.include_router(admin.router, prefix="/api/v1")
app.include_router(admin_data.router, prefix="/api/v1")
app.include_router(admin_backups.router, prefix="/api/v1")
app.include_router(admin_analytics.admin_router, prefix="/api/v1")
app.include_router(admin_analytics.router, prefix="/api/v1")
app.include_router(admin_developer.router, prefix="/api/v1")
app.include_router(admin_incidents.router, prefix="/api/v1")
app.include_router(admin_monitoring.router, prefix="/api/v1")
app.include_router(admin_security.router, prefix="/api/v1")
app.include_router(admin_settings.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(notifications.admin_router, prefix="/api/v1")
app.include_router(phase2.router, prefix="/api/v1")
app.include_router(sync.router, prefix="/api/v1")
app.include_router(public_dashboard.router, prefix="/api/v1")


@app.on_event("startup")
def startup() -> None:
    logger.info("Starting EPL STATLINE")
    with SessionLocal() as db:
        setting = db.get(PlatformSetting, "maintenance_mode")
        app.state.maintenance_mode = bool(setting.value) if setting is not None else False
    start_sync_scheduler()


@app.on_event("shutdown")
def shutdown() -> None:
    stop_sync_scheduler()


@app.get("/health")
def health():
    return {"status": "ok", "service": "EPL STATLINE"}