"""AI Gold Analyst & System Control Center API (providers, masked secrets, backups, logs, cache)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.ai.analyst_service import PROMPT_TEMPLATES, run_ai_analyst_chat
from backend.app.ai.providers import call_ai_provider
from backend.app.config import BACKUPS_DIR, PROJECT_ROOT, get_settings, mask_secret
from backend.app.database.models import (
    AiMessage,
    AiSession,
    AppSetting,
    AuditLog,
    ProviderRegistry,
    ProviderStatus,
)
from backend.app.database.session import backup_sqlite_database, get_db
from backend.app.providers.fred_macro import FredMacroAdapter
from backend.app.providers.gold_spot import AlphaVantageGoldAdapter, MetalsDevGoldAdapter
from backend.app.providers.mt5_bridge import Mt5LocalBridgeAdapter
from backend.app.providers.rss_news import RssNewsAdapter
from backend.app.providers.yahoo_market import YahooMarketAdapter
from backend.app.schemas.terminal import AiChatRequest, SettingsUpdateIn
from backend.app.services.audit_service import record_provider_health, write_audit_log
from backend.app.services.data_quality import global_cache

router = APIRouter(prefix="/api", tags=["AI & System"])


@router.get("/ai/templates")
def list_ai_templates() -> dict:
    return {"templates": PROMPT_TEMPLATES}


@router.get("/ai/sessions")
def list_ai_sessions(db: Session = Depends(get_db)) -> dict:
    sessions = db.query(AiSession).order_by(AiSession.id.desc()).limit(25).all()
    out = []
    for s in sessions:
        msgs = db.query(AiMessage).filter_by(session_id=s.id).order_by(AiMessage.id.asc()).all()
        out.append(
            {
                "id": s.id,
                "title": s.title,
                "provider_id": s.provider_id,
                "model_name": s.model_name,
                "created_at_utc": s.created_at_utc.isoformat(),
                "messages": [
                    {
                        "id": m.id,
                        "role": m.role,
                        "content": m.content,
                        "prompt_tokens": m.prompt_tokens,
                        "completion_tokens": m.completion_tokens,
                        "created_at_utc": m.created_at_utc.isoformat(),
                    }
                    for m in msgs
                ],
            }
        )
    return {"sessions": out}


@router.post("/ai/chat")
async def ai_chat(payload: AiChatRequest, db: Session = Depends(get_db)) -> dict:
    return await run_ai_analyst_chat(
        db,
        provider_id=payload.provider_id,
        model_override=payload.model,
        session_id=payload.session_id,
        template=payload.template,
        prompt=payload.prompt,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
    )


@router.get("/system/providers")
def get_providers(db: Session = Depends(get_db)) -> dict:
    regs = db.query(ProviderRegistry).order_by(ProviderRegistry.id.asc()).all()
    settings = get_settings()
    key_configured = {
        "alpha_vantage": bool(settings.alpha_vantage_api_key.strip()),
        "metals_dev": bool(settings.metals_dev_api_key.strip()),
        "fred": bool(settings.fred_api_key.strip()),
        "deepseek": bool(settings.deepseek_api_key.strip()),
        "openai": bool(settings.openai_api_key.strip()),
        "anthropic": bool(settings.anthropic_api_key.strip()),
        "openrouter": bool(settings.openrouter_api_key.strip()),
    }
    items = []
    for r in regs:
        st = (
            db.query(ProviderStatus)
            .filter_by(provider_id=r.provider_id)
            .order_by(ProviderStatus.id.desc())
            .first()
        )
        items.append(
            {
                "provider_id": r.provider_id,
                "name": r.name,
                "category": r.category,
                "is_enabled": r.is_enabled,
                "requires_api_key": r.requires_api_key,
                "key_configured": key_configured.get(r.provider_id, not r.requires_api_key),
                "rate_limit_per_min": r.rate_limit_per_min,
                "documentation_url": r.documentation_url,
                "notes": r.notes,
                "status": st.status if st else "OFFLINE",
                "latency_ms": st.latency_ms if st else None,
                "requests_today": st.requests_today if st else 0,
                "last_error": st.last_error if st else "",
                "checked_at_utc": st.checked_at_utc.isoformat() if st else None,
            }
        )
    return {"providers": items}


@router.post("/system/providers/{provider_id}/test")
async def test_provider(provider_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    if provider_id == "yahoo_finance":
        res = await YahooMarketAdapter().fetch_chart("GC", timeframe="D1", limit=10)
        record_provider_health(db, provider_id, res.status.value, latency_ms=res.latency_ms, error=res.error)
        return {"provider_id": provider_id, "status": res.status.value, "latency_ms": res.latency_ms, "error": res.error}
    if provider_id == "alpha_vantage":
        res = await AlphaVantageGoldAdapter().fetch_spot_quote()
        record_provider_health(db, provider_id, res.status.value, latency_ms=res.latency_ms, error=res.error)
        return {"provider_id": provider_id, "status": res.status.value, "latency_ms": res.latency_ms, "error": res.error}
    if provider_id == "metals_dev":
        res = await MetalsDevGoldAdapter().fetch_spot_quote()
        record_provider_health(db, provider_id, res.status.value, latency_ms=res.latency_ms, error=res.error)
        return {"provider_id": provider_id, "status": res.status.value, "latency_ms": res.latency_ms, "error": res.error}
    if provider_id == "fred":
        res = await FredMacroAdapter().fetch_series("DFII10", limit=5)
        record_provider_health(db, provider_id, res.status.value, latency_ms=res.latency_ms, error=res.error)
        return {"provider_id": provider_id, "status": res.status.value, "latency_ms": res.latency_ms, "error": res.error}
    if provider_id == "rss_news":
        res = await RssNewsAdapter().fetch_all_feeds(max_per_feed=3)
        record_provider_health(db, provider_id, res.status.value, latency_ms=res.latency_ms, error=res.error)
        return {"provider_id": provider_id, "status": res.status.value, "latency_ms": res.latency_ms, "error": res.error}
    if provider_id == "mt5_bridge":
        info = Mt5LocalBridgeAdapter().check_connection()
        st = "LIVE" if info.get("connected") else "OFFLINE"
        record_provider_health(db, provider_id, st, error=str(info.get("reason") or ""))
        return {"provider_id": provider_id, "status": st, **info}
    if provider_id in ("deepseek", "openai", "anthropic", "openrouter"):
        ai = await call_ai_provider(
            provider_id=provider_id,
            model_override=None,
            system_prompt="Reply with 'OK'.",
            user_message="Health ping.",
        )
        st = "LIVE" if ai.ok else "OFFLINE"
        record_provider_health(db, provider_id, st, error=ai.error)
        return {"provider_id": provider_id, "status": st, "model": ai.model, "error": ai.error}
    raise HTTPException(status_code=404, detail=f"Unknown provider: {provider_id}")


@router.get("/system/settings")
def get_masked_settings(db: Session = Depends(get_db)) -> dict:
    s = get_settings()
    stored = {r.key: json.loads(r.value_json) for r in db.query(AppSetting).all()}
    return {
        "app_name": s.app_name,
        "app_version": s.app_version,
        "host": s.host,
        "port": s.port,
        "display_timezone": stored.get("display_timezone", s.display_timezone),
        "refresh_interval_sec": stored.get("refresh_interval_sec", 60),
        "min_signal_confidence": stored.get("min_signal_confidence", 0.55),
        "mt5_enabled": s.mt5_enabled,
        "mt5_xauusd_symbol": s.mt5_xauusd_symbol,
        "mt5_dxy_symbol": s.mt5_dxy_symbol,
        "mt5_gc_symbol": s.mt5_gc_symbol,
        # Strictly masked: NEVER return raw secrets to the browser
        "alpha_vantage_api_key_masked": mask_secret(s.alpha_vantage_api_key),
        "metals_dev_api_key_masked": mask_secret(s.metals_dev_api_key),
        "fred_api_key_masked": mask_secret(s.fred_api_key),
        "deepseek_api_key_masked": mask_secret(s.deepseek_api_key),
        "openai_api_key_masked": mask_secret(s.openai_api_key),
        "anthropic_api_key_masked": mask_secret(s.anthropic_api_key),
        "openrouter_api_key_masked": mask_secret(s.openrouter_api_key),
    }


@router.post("/system/settings")
def update_settings(payload: SettingsUpdateIn, db: Session = Depends(get_db)) -> dict:
    env_path = PROJECT_ROOT / ".env"
    env_updates: dict[str, str] = {}

    if payload.display_timezone is not None:
        _save_app_setting(db, "display_timezone", payload.display_timezone)
        env_updates["DISPLAY_TIMEZONE"] = payload.display_timezone
    if payload.refresh_interval_sec is not None:
        _save_app_setting(db, "refresh_interval_sec", payload.refresh_interval_sec)
    if payload.min_signal_confidence is not None:
        _save_app_setting(db, "min_signal_confidence", payload.min_signal_confidence)

    secret_map = {
        "ALPHA_VANTAGE_API_KEY": payload.alpha_vantage_api_key,
        "METALS_DEV_API_KEY": payload.metals_dev_api_key,
        "FRED_API_KEY": payload.fred_api_key,
        "DEEPSEEK_API_KEY": payload.deepseek_api_key,
        "OPENAI_API_KEY": payload.openai_api_key,
        "ANTHROPIC_API_KEY": payload.anthropic_api_key,
        "OPENROUTER_API_KEY": payload.openrouter_api_key,
    }
    for env_k, val in secret_map.items():
        if val is not None and "***" not in val:
            env_updates[env_k] = val.strip()
            os.environ[env_k] = val.strip()

    if payload.mt5_enabled is not None:
        env_updates["MT5_ENABLED"] = "true" if payload.mt5_enabled else "false"
        os.environ["MT5_ENABLED"] = env_updates["MT5_ENABLED"]
    if payload.mt5_xauusd_symbol is not None:
        env_updates["MT5_XAUUSD_SYMBOL"] = payload.mt5_xauusd_symbol.strip()
        os.environ["MT5_XAUUSD_SYMBOL"] = env_updates["MT5_XAUUSD_SYMBOL"]
    if payload.mt5_dxy_symbol is not None:
        env_updates["MT5_DXY_SYMBOL"] = payload.mt5_dxy_symbol.strip()
        os.environ["MT5_DXY_SYMBOL"] = env_updates["MT5_DXY_SYMBOL"]
    if payload.mt5_gc_symbol is not None:
        env_updates["MT5_GC_SYMBOL"] = payload.mt5_gc_symbol.strip()
        os.environ["MT5_GC_SYMBOL"] = env_updates["MT5_GC_SYMBOL"]

    if env_updates:
        _persist_env_file(env_path, env_updates)
        get_settings.cache_clear()
        write_audit_log(db, "system", "update_settings", f"Updated backend settings keys: {sorted(env_updates.keys())}")

    return get_masked_settings(db)


@router.post("/system/backup")
def create_db_backup(db: Session = Depends(get_db)) -> dict:
    try:
        dest = backup_sqlite_database("manual")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Backup failed: {exc}")
    write_audit_log(db, "database", "backup", f"Created backup: {dest.name}")
    return {"backup_file": dest.name, "size_bytes": dest.stat().st_size, "created_at_utc": datetime.now(timezone.utc).isoformat()}


@router.get("/system/backups")
def list_backups() -> dict:
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(BACKUPS_DIR.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {
        "backups": [
            {"filename": f.name, "size_bytes": f.stat().st_size}
            for f in files[:20]
        ]
    }


@router.post("/system/cache/clear")
def clear_cache(db: Session = Depends(get_db)) -> dict:
    cleared = global_cache.clear()
    write_audit_log(db, "cache", "clear", f"Cleared {cleared} cached entries.")
    return {"cleared_entries": cleared}


@router.get("/system/logs")
def get_audit_logs(limit: int = Query(default=50, ge=5, le=300), db: Session = Depends(get_db)) -> dict:
    rows = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return {
        "logs": [
            {
                "id": r.id,
                "component": r.component,
                "action": r.action,
                "severity": r.severity,
                "message": r.message,
                "created_at_utc": r.created_at_utc.isoformat(),
            }
            for r in rows
        ]
    }


def _save_app_setting(db: Session, key: str, value: Any) -> None:
    row = db.query(AppSetting).filter_by(key=key).first()
    if row:
        row.value_json = json.dumps(value)
        row.updated_at_utc = datetime.now(timezone.utc)
    else:
        db.add(AppSetting(key=key, value_json=json.dumps(value), description="User configuration"))
    db.commit()


def _persist_env_file(env_path: Path, updates: dict[str, str]) -> None:
    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    existing_keys: dict[str, int] = {}
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        k = stripped.split("=", 1)[0].strip()
        existing_keys[k] = idx
    for k, v in updates.items():
        formatted = f'{k}="{v}"'
        if k in existing_keys:
            lines[existing_keys[k]] = formatted
        else:
            lines.append(formatted)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
