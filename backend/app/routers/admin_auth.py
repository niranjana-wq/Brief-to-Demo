"""POST /admin/login — completely separate from the client lead/attempt
flow: checks the admins table (in-memory for now, see db/memory_store.py)
and returns a JWT scoped only to admin routes. No shared session or token
type with the client side.
"""

from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.core.security import create_admin_token, verify_password
from app.db import repository
from app.schemas.admin import AdminLoginRequest, AdminLoginResponse

router = APIRouter(prefix="/admin", tags=["admin-auth"])


@router.post("/login", response_model=AdminLoginResponse)
async def admin_login(payload: AdminLoginRequest) -> AdminLoginResponse:
    admin = await repository.get_admin_by_email(payload.email)
    if admin is None or not verify_password(payload.password, admin.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password.")

    await repository.touch_admin_login(admin.id)
    settings = get_settings()
    token = create_admin_token(str(admin.id), admin.email)
    return AdminLoginResponse(access_token=token, expires_in=settings.jwt_expires_minutes * 60)
