"""
Google Calendar + Meet tool for the LangGraph agent.

When Google credentials are configured this tool creates a real Google Calendar
event and automatically attaches a Google Meet conference link.  When not
configured it falls back to the existing CalendarTool (ICS file).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

import structlog

from app.services.google_auth import is_configured as google_is_configured
from app.tools.base import Tool, ToolResult

logger = structlog.get_logger()


def _parse_datetime(value: str) -> datetime:
    now = datetime.now(timezone.utc)
    lowered = value.lower()
    if "tomorrow" in lowered:
        return (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    if "next week" in lowered:
        return (now + timedelta(weeks=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    # Try to extract time like "3pm", "15:00"
    time_match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", lowered)
    if time_match:
        hour = int(time_match.group(1))
        minute = int(time_match.group(2) or 0)
        meridiem = time_match.group(3) or ""
        if meridiem == "pm" and hour < 12:
            hour += 12
        elif meridiem == "am" and hour == 12:
            hour = 0
        candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate < now:
            candidate += timedelta(days=1)
        return candidate
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)


class GoogleCalendarTool(Tool):
    name = "google_calendar"
    description = (
        "Create a real Google Calendar event and auto-generate a Google Meet video link. "
        "Use for scheduling meetings, standups, reviews, or any timed event."
    )

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title", "WorkPilot Meeting"))
        description = str(arguments.get("description", "Scheduled via WorkPilot"))
        when_str = str(arguments.get("when", ""))
        duration_minutes = int(arguments.get("duration_minutes", 30))
        location = arguments.get("location")
        attendees = arguments.get("attendees", [])
        if isinstance(attendees, str):
            attendees = [a.strip() for a in attendees.split(",") if a.strip()]
        with_meet = bool(arguments.get("with_meet", True))

        starts_at = _parse_datetime(when_str) if when_str else None
        ends_at = None
        if starts_at:
            ends_at = starts_at + timedelta(minutes=duration_minutes)

        if google_is_configured():
            from app.services import google_calendar_service

            result = await google_calendar_service.create_event(
                title=title,
                description=description,
                starts_at=starts_at,
                ends_at=ends_at,
                attendees=attendees,
                location=location,
                with_meet=with_meet,
            )
            if "error" in result and result["error"] != "not_configured":
                return ToolResult(
                    self.name,
                    f"Google Calendar error: {result['error']}",
                    result,
                )

            if "error" not in result:
                meet_line = ""
                if result.get("meetLink"):
                    meet_line = f"\n🎥 **Google Meet**: [{result['meetLink']}]({result['meetLink']})"
                cal_line = ""
                if result.get("htmlLink"):
                    cal_line = f"\n📅 **Open in Google Calendar**: [{result['htmlLink']}]({result['htmlLink']})"
                output = (
                    f"✅ Google Calendar event created: **{title}**"
                    f"\n🕐 **When**: {result.get('starts_at', '')}"
                    f"{meet_line}"
                    f"{cal_line}"
                )
                return ToolResult(self.name, output, result)

        # Fallback: local ICS
        logger.info("google_calendar: falling back to ICS calendar")
        from app.tools.calendar import CalendarTool
        from app.core.database import SessionLocal
        async with SessionLocal() as session:
            fallback = CalendarTool(session)
            return await fallback.run(user_id, arguments)
