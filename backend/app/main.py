"""Free-Wave API entry point: ``uvicorn app.main:app --reload``."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import audio, insights, instruments, jobs, music, projects, speech, translate, wave
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.schemas.usr import USR_VERSION

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(
    title="Free-Wave API",
    version="0.1.0",
    description="Universal sound analysis, translation and experimentation engine.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    # Local studio: any localhost port may call the API (dev servers move ports when one is taken).
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["*"],
    allow_headers=["*"],
)
install_error_handlers(app)

for router in (audio.router, music.router, wave.router, instruments.router, insights.router, translate.router,
               projects.router, jobs.router, speech.router):
    app.include_router(router)


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    """Healthy only if storage is writable, which every endpoint depends on."""
    probe = settings.storage_dir / ".health"
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    probe.write_text("ok")
    probe.unlink()
    return {"status": "ok", "usr_version": USR_VERSION, "max_upload_mb": settings.max_upload_bytes // (1024 * 1024),
            "max_duration_s": settings.max_duration_s}
