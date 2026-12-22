from fastapi import Depends, HTTPException, status

from app.api.dependencies.auth import get_current_active_user
from app.models.user import User, UserRole


def require_roles(*allowed_roles: UserRole):
    def dependency(current_user: User = Depends(get_current_active_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return dependency