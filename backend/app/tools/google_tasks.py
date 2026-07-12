"""
Google Tasks tool for the LangGraph agent.

Saves a task (note/to-do) to the user's Google Tasks default list.
Falls back to the existing NotesTool (PostgreSQL) when Google is not configured.
"""

from __future__ import annotations

from typing import Any

import structlog

from app.services.google_auth import is_configured as google_is_configured
from app.tools.base import Tool, ToolResult

logger = structlog.get_logger()


class GoogleTasksTool(Tool):
    name = "google_tasks"
    description = (
        "Save a note or to-do as a real Google Task in the user's Google Tasks list. "
        "Use when the user wants to save a note, create a task, or add a reminder to Google."
    )

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title", "WorkPilot Note"))
        notes = str(arguments.get("body", arguments.get("notes", "")))

        if google_is_configured():
            from app.services import google_tasks_service

            result = await google_tasks_service.create_task(title=title, notes=notes)
            if "error" in result and result["error"] != "not_configured":
                return ToolResult(self.name, f"Google Tasks error: {result['error']}", result)
            if "error" not in result:
                output = (
                    f"✅ Google Task created: **{result.get('title', title)}**"
                    + (f"\n📝 Notes: {notes}" if notes else "")
                )
                return ToolResult(self.name, output, result)

        # Fallback: PostgreSQL notes
        logger.info("google_tasks: falling back to local notes")
        from app.tools.notes import NotesTool
        from app.core.database import SessionLocal
        async with SessionLocal() as session:
            fallback = NotesTool(session)
            return await fallback.run(user_id, {"title": title, "body": notes})
