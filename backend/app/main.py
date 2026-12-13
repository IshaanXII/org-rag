import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import schemas
from .config import settings
from .db import Base, SessionLocal, engine
from .hosted import reset_hosted_data, seed_hosted_demo
from .routers import admin, auth, chat, departments
from .seed import seed_core

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.hosted_demo and settings.hosted_reset:
        reset_hosted_data()
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        admin_created = seed_core(db)
        if settings.hosted_demo:
            seed_hosted_demo(db)
    if admin_created:
        logger.warning(
            "Seeded default administrator %s with the configured ADMIN_PASSWORD. "
            "Change it before exposing this service.",
            settings.admin_email,
        )
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    version=settings.app_version,
    description="Organization-wide multi-agent RAG assistant with department-level RBAC.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(departments.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/api/health", response_model=schemas.HealthOut, tags=["system"])
def health():
    return schemas.HealthOut(status="ok", app=settings.app_name, version=settings.app_version)


frontend_dist: Path = settings.frontend_dist
if frontend_dist.exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
            raise HTTPException(status_code=404, detail="Not found")
        if full_path:
            candidate = (frontend_dist / full_path).resolve()
            try:
                candidate.relative_to(frontend_dist.resolve())
            except ValueError:
                raise HTTPException(status_code=404, detail="Not found")
            if candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(frontend_dist / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def root():
        return {
            "app": settings.app_name,
            "message": "API is running. Build the frontend (npm run build) or use the Vite dev server.",
            "docs": "/docs",
        }
