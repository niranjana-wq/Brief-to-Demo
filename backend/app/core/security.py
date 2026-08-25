"""Admin auth primitives: password hashing and JWT issuance/verification.

Completely separate from the client lead/attempt flow — there is no shared
session or token type between the two. Admin tokens are scoped with
"scope": "admin" and only that scope is ever accepted by require_admin().
"""

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from app.core.config import get_settings

bearer_scheme = HTTPBearer(auto_error=False)

# Used directly rather than through passlib: passlib 1.7.x's bcrypt backend
# probe is broken against bcrypt>=4.1 (a well-known, still-unfixed upstream
# incompatibility), and passlib itself has had no real release since 2020.

_BCRYPT_MAX_BYTES = 72  # bcrypt silently ignores/rejects anything past this


def hash_password(password: str) -> str:
    truncated = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.hashpw(truncated, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    truncated = password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    return bcrypt.checkpw(truncated, password_hash.encode("utf-8"))


def create_admin_token(admin_id: str, email: str) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expires_minutes)
    payload = {"sub": admin_id, "email": email, "scope": "admin", "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_admin_token(token: str) -> dict[str, Any] | None:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None
    if payload.get("scope") != "admin":
        return None
    return payload


def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """FastAPI dependency guarding every /admin/* data route.

    Expects `Authorization: Bearer <token>` issued by POST /admin/login.
    """
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing admin token.")
    payload = decode_admin_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired admin token.")
    return payload
