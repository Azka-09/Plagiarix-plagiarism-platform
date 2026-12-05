from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import client_key, limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models import Role, User
from app.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services import audit

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    limiter.check(client_key(request, "register"), get_settings().login_rate_limit_per_minute)
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    # Self-registration always creates students; admins assign teacher/admin roles.
    user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password), role=Role.STUDENT)
    db.add(user)
    db.commit()
    audit.record(db, "user.register", user.id, "user", user.id, request)
    return TokenResponse(access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    limiter.check(client_key(request, "login"), get_settings().login_rate_limit_per_minute)
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        audit.record(db, "user.login_failed", None, "user", None, request, {"email": body.email.lower()})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is disabled.")
    user.last_login_at = datetime.now(UTC)
    db.commit()
    audit.record(db, "user.login", user.id, "user", user.id, request)
    return TokenResponse(access_token=create_access_token(user.id, user.role), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
