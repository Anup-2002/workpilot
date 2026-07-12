"""
Google Tasks service.

Uses the Tasks API v1 to create and list tasks in the user's default task list.
Google Keep does not expose a public API, so Tasks is used as the equivalent
productivity surface for saving notes/to-dos through WorkPilot.

All blocking SDK calls are run in asyncio.to_thread.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import structlog

logger = structlog.get_logger()


def _build_service():
    from app.services.google_auth import get_credentials

    try:
        from googleapiclient.discovery import build
    except ImportError:
        return None

    creds = get_credentials()
    if not creds:
        return None
    try:
        return build("tasks", "v1", credentials=creds, cache_discovery=False)
    except Exception as exc:
        logger.warning("google_tasks: build failed", error=str(exc))
        return None


def _sync_get_default_tasklist(service) -> str:
    """Return the id of the user's default task list (@default)."""
    try:
        lists = service.tasklists().list().execute()
        items = lists.get("items", [])
        if items:
            return items[0]["id"]
    except Exception:
        pass
    return "@default"


def _sync_create_task(title: str, notes: str) -> dict[str, Any]:
    service = _build_service()
    if not service:
        return {"error": "not_configured"}
    tasklist_id = _sync_get_default_tasklist(service)
    body = {"title": title, "notes": notes}
    try:
        result = service.tasks().insert(tasklist=tasklist_id, body=body).execute()
        return {
            "id": result.get("id"),
            "title": result.get("title"),
            "notes": result.get("notes", ""),
            "selfLink": result.get("selfLink"),
        }
    except Exception as exc:
        logger.error("google_tasks: create_task failed", error=str(exc))
        return {"error": str(exc)}


def _sync_list_tasks(max_results: int = 20) -> list[dict[str, Any]]:
    service = _build_service()
    if not service:
        return []
    tasklist_id = _sync_get_default_tasklist(service)
    try:
        result = (
            service.tasks()
            .list(tasklist=tasklist_id, maxResults=max_results, showCompleted=False)
            .execute()
        )
        tasks = []
        for item in result.get("items", []):
            tasks.append({
                "id": item.get("id"),
                "title": item.get("title", ""),
                "notes": item.get("notes", ""),
                "status": item.get("status", "needsAction"),
                "due": item.get("due"),
            })
        return tasks
    except Exception as exc:
        logger.error("google_tasks: list_tasks failed", error=str(exc))
        return []


async def create_task(title: str, notes: str = "") -> dict[str, Any]:
    return await asyncio.to_thread(_sync_create_task, title, notes)


async def list_tasks(max_results: int = 20) -> list[dict[str, Any]]:
    return await asyncio.to_thread(_sync_list_tasks, max_results)
