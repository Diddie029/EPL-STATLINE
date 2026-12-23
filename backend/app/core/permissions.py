from enum import Enum

from fastapi import Depends, HTTPException, status

from app.api.dependencies.auth import get_current_active_user
from app.models.user import User, UserRole


class Permission(str, Enum):
    ADMIN_OVERVIEW_READ = "admin.overview.read"
    USERS_READ = "admin.users.read"
    USERS_MANAGE = "admin.users.manage"
    DATA_READ = "admin.data.read"
    DATA_MANAGE = "admin.data.manage"
    SYNC_READ = "admin.sync.read"
    SYNC_RUN = "admin.sync.run"
    SCHEDULER_READ = "admin.scheduler.read"
    SCHEDULER_MANAGE = "admin.scheduler.manage"
    DEVELOPER_READ = "admin.developer.read"
    REQUEST_LOG_READ = "admin.requests.read"
    DATABASE_INSPECT = "admin.database.inspect"
    SYSTEM_READ = "admin.system.read"
    SECURITY_READ = "admin.security.read"
    AUDIT_READ = "admin.audit.read"
    SETTINGS_READ = "admin.settings.read"
    SETTINGS_MANAGE = "admin.settings.manage"
    FEATURE_FLAGS_READ = "admin.feature_flags.read"
    FEATURE_FLAGS_MANAGE = "admin.feature_flags.manage"
    ANALYTICS_READ = "admin.analytics.read"
    INCIDENTS_READ = "admin.incidents.read"
    INCIDENTS_MANAGE = "admin.incidents.manage"
    NOTIFICATIONS_READ = "admin.notifications.read"
    NOTIFICATIONS_MANAGE = "admin.notifications.manage"
    BACKUPS_READ = "admin.backups.read"
    BACKUPS_CREATE = "admin.backups.create"
    BACKUPS_RESTORE = "admin.backups.restore"


_ADMIN_PERMISSIONS = frozenset(Permission)

ROLE_PERMISSIONS = {
    UserRole.SUPER_ADMIN: _ADMIN_PERMISSIONS,
    UserRole.ADMIN: frozenset(
        {
            Permission.ADMIN_OVERVIEW_READ,
            Permission.USERS_READ,
            Permission.USERS_MANAGE,
            Permission.DATA_READ,
            Permission.DATA_MANAGE,
            Permission.SYNC_READ,
            Permission.SYNC_RUN,
            Permission.SCHEDULER_READ,
            Permission.SCHEDULER_MANAGE,
            Permission.DEVELOPER_READ,
            Permission.REQUEST_LOG_READ,
            Permission.DATABASE_INSPECT,
            Permission.SYSTEM_READ,
            Permission.SECURITY_READ,
            Permission.AUDIT_READ,
            Permission.SETTINGS_READ,
            Permission.FEATURE_FLAGS_READ,
            Permission.FEATURE_FLAGS_MANAGE,
            Permission.ANALYTICS_READ,
            Permission.INCIDENTS_READ,
            Permission.INCIDENTS_MANAGE,
            Permission.NOTIFICATIONS_READ,
            Permission.NOTIFICATIONS_MANAGE,
            Permission.BACKUPS_READ,
        }
    ),
    UserRole.ANALYST: frozenset(),
    UserRole.USER: frozenset(),
    UserRole.GUEST: frozenset(),
}


def has_permission(user: User, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(user.role, frozenset())


def require_permissions(*required_permissions: Permission):
    def dependency(current_user: User = Depends(get_current_active_user)) -> User:
        if not all(has_permission(current_user, permission) for permission in required_permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return dependency


def require_roles(*allowed_roles: UserRole):
    def dependency(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return dependency