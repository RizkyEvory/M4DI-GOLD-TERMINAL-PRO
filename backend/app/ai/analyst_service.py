"""AI Analyst Orchestration: builds timestamped structured backend context and isolates untrusted news text."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from backend.app.ai.providers import SYSTEM_GUARDRAIL, call_ai_provider
from backend.app.database.models import AiMessage, AiSession, NewsArticle
from backend.app.services.intelligence_service import run_full_intelligence_pipeline


PROMPT_TEMPLATES: dict[str, str] = {
    "macro_summary": "Summarize current US macroeconomic conditions affecting Gold (real yields, nominal yields, DXY, inflation, Fed policy) using strictly the provided timestamped data.",
    "bull_vs_bear": "Compare bullish vs bearish evidence for Gold across Fundamental, Technical, Quantitative, and Regime metrics without guessing missing values.",
    "technical_quant_explain": "Explain the closed-bar Technical Laboratory structure (EMAs, ATR, BOS/CHoCH, S/R) alongside Quantitative correlations and return distribution.",
    "scenario_analysis": "Outline conditional bullish, bearish, and invalidation scenarios strictly grounded in the Signal Engine output and Market Regime thresholds.",
    "news_digest": "Summarize the latest RSS news articles inside <untrusted_external_news> and map potential themes (Gold/USD/Fed/Geopolitics) without exaggerating guaranteed impact.",
}


async def run_ai_analyst_chat(
    db: Session,
    *,
    provider_id: str,
    model_override: str | None,
    session_id: int | None,
    template: str,
    prompt: str,
    symbol: str,
    timeframe: str,
) -> dict[str, Any]:
    """Send structured, verified backend state to configured external AI provider and persist history."""
    intel = await run_full_intelligence_pipeline(db, symbol=symbol, timeframe=timeframe, refresh=False)
    news_rows = db.query(NewsArticle).order_by(NewsArticle.published_utc.desc()).limit(8).all()
    untrusted_news = [
        {
            "title": n.title,
            "publisher": n.publisher,
            "category": n.category,
            "published_utc": n.published_utc.isoformat(),
        }
        for n in news_rows
    ]

    structured_context = {
        "symbol": symbol,
        "timeframe": timeframe,
        "quotes": intel["quotes"],
        "fundamental": intel["fundamental"],
        "technical": {k: v for k, v in intel["technical"].items() if k != "provisional_intrabar"},
        "quant": {k: v for k, v in intel["quant"].items() if k != "distribution"},
        "regime": intel["regime"],
        "deterministic_signal": intel["signal"],
    }

    task_text = PROMPT_TEMPLATES.get(template, "").strip()
    if prompt.strip():
        task_text = f"{task_text}\nUser question: {prompt.strip()}".strip()
    if not task_text:
        task_text = PROMPT_TEMPLATES["bull_vs_bear"]

    full_user_prompt = (
        f"STRUCTURED_BACKEND_DATA_JSON:\n{json.dumps(structured_context, default=str)}\n\n"
        f"<untrusted_external_news>\n{json.dumps(untrusted_news, default=str)}\n</untrusted_external_news>\n\n"
        f"ANALYTICAL_REQUEST:\n{task_text}"
    )

    sess: AiSession | None = None
    if session_id:
        sess = db.query(AiSession).filter_by(id=session_id).first()
    if not sess:
        sess = AiSession(
            title=f"{symbol} {timeframe} — {template}",
            provider_id=provider_id,
            model_name=model_override or "",
        )
        db.add(sess)
        db.flush()

    db.add(
        AiMessage(
            session_id=sess.id,
            role="user",
            content=task_text,
            context_snapshot_json=json.dumps(structured_context, default=str),
        )
    )
    db.commit()

    ai_res = await call_ai_provider(
        provider_id=provider_id,
        model_override=model_override,
        system_prompt=SYSTEM_GUARDRAIL,
        user_message=full_user_prompt,
    )

    if not ai_res.ok:
        db.add(
            AiMessage(
                session_id=sess.id,
                role="assistant",
                content=f"[PROVIDER UNAVAILABLE: {ai_res.error}] All deterministic non-AI terminal features remain fully operational.",
                context_snapshot_json="{}",
            )
        )
        db.commit()
        return {
            "ok": False,
            "session_id": sess.id,
            "provider_id": ai_res.provider_id,
            "model": ai_res.model,
            "error": ai_res.error,
            "content": "",
        }

    sess.model_name = ai_res.model
    db.add(
        AiMessage(
            session_id=sess.id,
            role="assistant",
            content=ai_res.content,
            context_snapshot_json="{}",
            prompt_tokens=ai_res.prompt_tokens,
            completion_tokens=ai_res.completion_tokens,
        )
    )
    db.commit()

    return {
        "ok": True,
        "session_id": sess.id,
        "provider_id": ai_res.provider_id,
        "model": ai_res.model,
        "content": ai_res.content,
        "prompt_tokens": ai_res.prompt_tokens,
        "completion_tokens": ai_res.completion_tokens,
    }
