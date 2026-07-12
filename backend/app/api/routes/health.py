import time

import httpx
from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage

from app.config.settings import settings
from app.core.database import get_session
from app.services.llm import get_chat_model

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/health/ready")
async def readiness(session: AsyncSession = Depends(get_session)):
    started = time.perf_counter()
    checks: dict[str, dict[str, str | bool]] = {}

    try:
        await session.execute(text("SELECT 1"))
        checks["postgres"] = {"ok": True, "detail": "connected"}
    except Exception as exc:
        checks["postgres"] = {"ok": False, "detail": str(exc)}

    try:
        redis = Redis.from_url(settings.redis_url, decode_responses=True)
        await redis.ping()
        await redis.aclose()
        checks["redis"] = {"ok": True, "detail": "connected"}
    except Exception as exc:
        checks["redis"] = {"ok": False, "detail": str(exc)}

    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{settings.qdrant_url}/collections")
            response.raise_for_status()
        checks["qdrant"] = {"ok": True, "detail": "connected"}
    except Exception as exc:
        checks["qdrant"] = {"ok": False, "detail": str(exc)}

    checks["llm"] = {
        "ok": settings.llm_provider == "local"
        or (settings.llm_provider == "openai" and bool(settings.openai_api_key))
        or (settings.llm_provider == "gemini" and bool(settings.gemini_api_key)),
        "detail": f"provider={settings.llm_provider}",
    }
    checks["smtp"] = {
        "ok": settings.email_provider != "smtp"
        or bool(settings.smtp_host and settings.smtp_username and settings.smtp_password and settings.smtp_from_email),
        "detail": f"provider={settings.email_provider}",
    }
    checks["imap"] = {
        "ok": bool(settings.imap_host and settings.imap_username and settings.imap_password),
        "detail": "configured" if settings.imap_host and settings.imap_username and settings.imap_password else "not configured",
    }

    required = ["postgres", "redis", "qdrant", "llm", "smtp"]
    status = "ready" if all(bool(checks[name]["ok"]) for name in required) else "degraded"
    return {
        "status": status,
        "route": "/health/ready",
        "checks": checks,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


@router.get("/health/llm")
async def llm_health():
    started = time.perf_counter()
    provider = settings.llm_provider
    try:
        chat_model = get_chat_model()
        response = await chat_model.ainvoke([HumanMessage(content="Health check. Reply with exactly: OK")])
        text_resp = response.content
        fallback_used = "Provider diagnostic:" in text_resp
        return {
            "status": "degraded" if fallback_used else "ok",
            "route": "/health/llm",
            "provider": provider,
            "fallback_used": fallback_used,
            "sample": text_resp[:300],
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    except Exception as exc:
        return {
            "status": "failed",
            "route": "/health/llm",
            "provider": provider,
            "error": str(exc),
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
