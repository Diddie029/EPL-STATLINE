import shutil

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.permissions import Permission, require_permissions
from app.database.session import get_db
from app.models.admin_center import BackupRun
from app.models.user import User

router = APIRouter(prefix="/admin/backups", tags=["administration", "backups"])


@router.get("")
def backup_status(
    db: Session = Depends(get_db),
    _: User = Depends(require_permissions(Permission.BACKUPS_READ)),
):
    configured_directory = getattr(settings, "backup_storage_directory", None)
    pg_dump_available = shutil.which("pg_dump") is not None
    storage_available = bool(configured_directory)
    items = db.scalars(select(BackupRun).order_by(BackupRun.started_at.desc()).limit(50)).all()
    return {
        "capability": {
            "available": False,
            "pg_dump_available": pg_dump_available,
            "secure_storage_configured": storage_available,
            "creation_implemented": False,
            "restore_implemented": False,
            "reason": "Backup creation and restore are not implemented; no backup action is enabled.",
        },
        "items": [
            {
                "id": item.id,
                "status": item.status,
                "artifact_name": item.artifact_name,
                "size_bytes": item.size_bytes,
                "checksum_sha256": item.checksum_sha256,
                "error_summary": item.error_summary,
                "started_at": item.started_at,
                "completed_at": item.completed_at,
            }
            for item in items
        ],
    }
