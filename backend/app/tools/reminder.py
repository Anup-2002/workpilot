from datetime import datetime, timedelta
import json
from uuid import uuid4
from typing import Any
from app.tools.calendar import CalendarTool
from app.tools.base import Tool, ToolResult


class ReminderTool(CalendarTool):
    name = "reminder"
    description = "Set a time reminder for a task."

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        task = str(arguments.get("task", "Reminder"))
        when = str(arguments.get("when", ""))
        
        title = f"Reminder: {task}"
        description = f"Time reminder created from WorkPilot: {task}"
        
        starts_at = self._parse_start(when)
        ends_at = starts_at + timedelta(minutes=5)
        
        event_id = str(uuid4())
        ics_path = self._write_ics(event_id, title, description, starts_at, ends_at, None, [])
        
        event = await self.repository.create(
            user_id=user_id,
            title=title,
            description=description,
            starts_at=starts_at,
            ends_at=ends_at,
            location=None,
            attendees=json.dumps([]),
            ics_path=str(ics_path),
        )
        return ToolResult(
            self.name,
            f"Reminder set successfully: '{task}' for {starts_at.strftime('%Y-%m-%d %H:%M UTC')}",
            {"id": event.id, "ics_path": str(ics_path)},
        )
