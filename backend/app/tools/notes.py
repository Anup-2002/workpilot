from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.note_repository import NoteRepository
from app.tools.base import Tool, ToolResult


class NotesTool(Tool):
    name = "notes"
    description = "Create a note."

    def __init__(self, session: AsyncSession):
        self.repository = NoteRepository(session)

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        title = str(arguments.get("title", "Untitled note"))
        body = str(arguments.get("body", ""))
        note = await self.repository.create(user_id, title, body)
        return ToolResult(self.name, f"Note saved: {note.title}", {"id": note.id})

