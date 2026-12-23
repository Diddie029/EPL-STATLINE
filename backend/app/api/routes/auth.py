from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserResponse
from app.api.dependencies.auth import get_current_active_user
from app.services.admin_operations import get_platform_setting, record_security_event

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if not get_platform_setting(db, "registration_enabled", True):
        raise HTTPException(status_code=403, detail="Registration is currently disabled")
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email address is already registered")
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=409, detail="Username is already registered")

    user = User(
        username=payload.username,
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.flush()
        record_security_event(
            db,
            event_type="account.registered",
            success=True,
            request_id=request.state.request_id,
            ip_address=request.client.host if request.client else None,
            user_id=user.id,
        )
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="User already exists")

    token = create_access_token(str(user.id), user.role.value)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        record_security_event(
            db,
            event_type="auth.login.failed",
            success=False,
            request_id=request.state.request_id,
            ip_address=request.client.host if request.client else None,
            user_id=user.id if user is not None else None,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        record_security_event(
            db,
            event_type="auth.login.blocked",
            success=False,
            request_id=request.state.request_id,
            ip_address=request.client.host if request.client else None,
            user_id=user.id,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive account")

    user.last_login_at = datetime.now(timezone.utc)
    record_security_event(
        db,
        event_type="auth.login.succeeded",
        success=True,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        user_id=user.id,
    )
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id), user.role.value)
    return AuthResponse(access_token=token, user=UserResponse.model_validate(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_active_user)):
    return current_user
