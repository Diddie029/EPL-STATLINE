from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.session import get_db

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def api_health(db: Session = Depends(get_db)):
    database_healthy = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database_healthy = False
    return {"status": "ok" if database_healthy else "degraded", "database": "healthy" if database_healthy else "unhealthy"}
