"""FastAPI app entrypoint: CORS, static file mount for local-disk uploads,
router registration, and a startup seed for the mock admin account.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.security import hash_password
from app.db import repository
from app.routers import admin_auth, admin_dashboard, attempts, decisions, leads, modules

settings = get_settings()
Path(settings.file_storage_dir).mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Seed the same mock admin the frontend's lib/auth.js placeholder used,
    # so local dev works out of the box. Remove/replace once real admin
    # provisioning exists.
    existing = await repository.get_admin_by_email("admin@conjure.dev")
    if existing is None:
        await repository.create_admin("admin@conjure.dev", hash_password("conjure-admin"))
    yield


app = FastAPI(title="Conjure API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=settings.file_storage_dir), name="uploads")

app.include_router(leads.router)
app.include_router(attempts.router)
app.include_router(modules.router)
app.include_router(decisions.router)
app.include_router(admin_auth.router)
app.include_router(admin_dashboard.router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
