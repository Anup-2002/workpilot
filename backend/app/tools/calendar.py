import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.repositories.integration_repository import CalendarEventRepository
from app.tools.base import Tool, ToolResult


class CalendarTool(Tool):
    name = "calendar"
    description = "Create a stored calendar event and export a real ICS file."

    def __init__(self, session: AsyncSession):
        self.repository = CalendarEventRepository(session)

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title", "Working session"))
        description = str(arguments.get("description", "Created from WorkPilot"))
        starts_at = self._parse_start(str(arguments.get("when", "")))
        ends_at = starts_at + timedelta(minutes=int(arguments.get("duration_minutes", 30)))
        location = arguments.get("location")
        attendees = arguments.get("attendees", [])
        if isinstance(attendees, str):
            attendees = [attendees]

        event_id = str(uuid4())
        ics_path = self._write_ics(event_id, title, description, starts_at, ends_at, location, attendees)
        event = await self.repository.create(
            user_id=user_id,
            title=title,
            description=description,
            starts_at=starts_at,
            ends_at=ends_at,
            location=str(location) if location else None,
            attendees=json.dumps(attendees),
            ics_path=str(ics_path),
        )
        return ToolResult(
            self.name,
            f"Calendar event created: {title} at {starts_at.strftime('%Y-%m-%d %H:%M UTC')}",
            {"id": event.id, "ics_path": str(ics_path)},
        )

    def _parse_start(self, value: str) -> datetime:
        now = datetime.now(timezone.utc)
        lowered = value.lower()
        if "tomorrow" in lowered:
            return (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)

    def _write_ics(
        self,
        event_id: str,
        title: str,
        description: str,
        starts_at: datetime,
        ends_at: datetime,
        location: Any,
        attendees: list[str],
    ) -> Path:
        directory = Path("uploads/calendar")
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{event_id}.ics"
        attendee_lines = "\n".join(f"ATTENDEE:mailto:{attendee}" for attendee in attendees)
        organizer = settings.calendar_organizer_email or settings.smtp_from_email or "workpilot@example.com"
        content = "\n".join(
            [
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//WorkPilot//Calendar//EN",
                "BEGIN:VEVENT",
                f"UID:{event_id}@workpilot.local",
                f"DTSTAMP:{self._ics_time(datetime.now(timezone.utc))}",
                f"DTSTART:{self._ics_time(starts_at)}",
                f"DTEND:{self._ics_time(ends_at)}",
                f"SUMMARY:{self._escape(title)}",
                f"DESCRIPTION:{self._escape(description)}",
                f"ORGANIZER:mailto:{organizer}",
                f"LOCATION:{self._escape(str(location or ''))}",
                attendee_lines,
                "END:VEVENT",
                "END:VCALENDAR",
                "",
            ]
        )
        path.write_text(content, encoding="utf-8")
        return path

    def _ics_time(self, value: datetime) -> str:
        return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _escape(self, value: str) -> str:
        return value.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")
