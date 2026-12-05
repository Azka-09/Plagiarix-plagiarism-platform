from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import Role, Submission, User

bearer = HTTPBearer(auto_error=False)
UNPROCESSABLE = 422  # literal keeps compatibility across Starlette versions


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_roles(*roles: Role) -> Callable:
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")
        return user

    return checker


def is_staff(user: User) -> bool:
    return user.role in (Role.ADMIN, Role.TEACHER)


def can_view_owner(user: User, owner_id: int | None) -> bool:
    return is_staff(user) or owner_id == user.id


def get_submission_for_user(submission_id: int, user: User, db: Session) -> Submission:
    submission = db.get(Submission, submission_id)
    if submission is None or not can_view_owner(user, submission.owner_id):
        # 404 for both cases avoids revealing which IDs exist.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    return submission


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
