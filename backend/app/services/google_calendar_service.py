"""
Google Calendar + Google Meet service.

Wraps the Calendar API v3.  Every public method runs in a thread pool
via asyncio.to_thread so it stays non-blocking inside FastAPI / LangGraph.

Falls back gracefully when credentials are not configured.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import structlog

logger = structlog.get_logger()


def _build_service():
    """Return an authorised Google Calendar service object, or None."""
    from app.services.google_auth import get_credentials

    try:
        from googleapiclient.discovery import build
    except ImportError:
        return None

    creds = get_credentials()
    if not creds:
        return None
    try:
        return build("calendar", "v3", credentials=creds, cache_discovery=False)
    except Exception as exc:
        logger.warning("google_calendar: build failed", error=str(exc))
        return None


def _sync_create_event(
    title: str,
    description: str,
    starts_at: datetime,
    ends_at: datetime,
    attendees: list[str],
    location: str | None,
    with_meet: bool,
) -> dict[str, Any]:
    service = _build_service()
    if not service:
        return {"error": "not_configured"}

    body: dict[str, Any] = {
        "summary": title,
        "description": description,
        "start": {"dateTime": starts_at.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": ends_at.isoformat(), "timeZone": "UTC"},
        "attendees": [{"email": e} for e in attendees if e],
    }
    if location:
        body["location"] = location
    if with_meet:
        import uuid
        body["conferenceData"] = {
            "createRequest": {
                "requestId": str(uuid.uuid4()),
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        }

    try:
        result = (
            service.events()
            .insert(
                calendarId="primary",
                body=body,
                conferenceDataVersion=1 if with_meet else 0,
                sendUpdates="all" if attendees else "none",
            )
            .execute()
        )
        meet_link = None
        if with_meet and result.get("conferenceData"):
            for ep in result["conferenceData"].get("entryPoints", []):
                if ep.get("entryPointType") == "video":
                    meet_link = ep.get("uri")
                    break
        return {
            "id": result.get("id"),
            "htmlLink": result.get("htmlLink"),
            "meetLink": meet_link,
            "title": title,
            "starts_at": starts_at.isoformat(),
        }
    except Exception as exc:
        logger.error("google_calendar: create_event failed", error=str(exc))
        return {"error": str(exc)}


def _sync_list_events(max_results: int = 10) -> list[dict[str, Any]]:
    service = _build_service()
    if not service:
        return []
    now = datetime.now(timezone.utc).isoformat()
    try:
        result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=now,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        events = []
        for item in result.get("items", []):
            start = item.get("start", {})
            events.append({
                "id": item.get("id"),
                "title": item.get("summary", "No title"),
                "description": item.get("description", ""),
                "start": start.get("dateTime") or start.get("date"),
                "htmlLink": item.get("htmlLink"),
                "meetLink": _extract_meet_link(item),
            })
        return events
    except Exception as exc:
        logger.error("google_calendar: list_events failed", error=str(exc))
        return []


def _extract_meet_link(event: dict) -> str | None:
    conf = event.get("conferenceData", {})
    for ep in conf.get("entryPoints", []):
        if ep.get("entryPointType") == "video":
            return ep.get("uri")
    return None


async def create_event(
    title: str,
    description: str = "",
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    attendees: list[str] | None = None,
    location: str | None = None,
    with_meet: bool = True,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    starts_at = starts_at or (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    ends_at = ends_at or (starts_at + timedelta(minutes=30))
    return await asyncio.to_thread(
        _sync_create_event, title, description, starts_at, ends_at, attendees or [], location, with_meet
    )


async def list_events(max_results: int = 10) -> list[dict[str, Any]]:
    return await asyncio.to_thread(_sync_list_events, max_results)
