from typing import Any

from app.tools.base import Tool, ToolResult


class DocumentTool(Tool):
    name = "document"
    description = "Work with the active uploaded document."

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        action = str(arguments.get("action", "inspect"))
        return ToolResult(self.name, f"Document action completed: {action}")

