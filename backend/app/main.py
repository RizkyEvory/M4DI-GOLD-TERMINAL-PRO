"""M4DI~UciH4 GOLD TERMINAL PRO — FastAPI Application Entrypoint."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.app.api.routes_ai_system import router as ai_system_router
from backend.app.api.routes_intelligence import router as intelligence_router
from backend.app.api.routes_market import router as market_router
from backend.app.config import FRONTEND_DIST_DIR, get_settings
from backend.app.database.seed import seed_reference_data
from backend.app.database.session import SessionLocal, init_db
from backend.app.services.audit_service import write_audit_log
from backend.app.services.market_service import get_all_key_quotes


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_reference_data(db)
        write_audit_log(db, "system", "startup", "M4DI~UciH4 GOLD TERMINAL PRO initialized cleanly.")
    finally:
        db.close()
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

# Security Rule: Strictly restrict local API cross-origin access to localhost
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["System"])
def health_check() -> dict:
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "OK" if db_ok else "DEGRADED",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "author": "M4DI~UciH4",
        "database_ok": db_ok,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "analytical_only": True,
    }


@app.websocket("/ws/telemetry")
async def telemetry_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                quotes = await get_all_key_quotes(db, refresh=False)
            finally:
                db.close()
            await websocket.send_json(
                {
                    "type": "telemetry_tick",
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "quotes": quotes,
                }
            )
            await asyncio.sleep(15)
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass


app.include_router(market_router)
app.include_router(intelligence_router)
app.include_router(ai_system_router)


# Single-Origin Production Static Frontend Serving
if (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate: Path = (FRONTEND_DIST_DIR / full_path).resolve()
        if full_path and candidate.is_file() and FRONTEND_DIST_DIR.resolve() in candidate.parents:
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
