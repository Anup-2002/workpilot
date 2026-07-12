from typing import Any

from app.tools.base import Tool, ToolResult


class SearchTool(Tool):
    name = "search"
    description = "Search the local workspace knowledge index."

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        query = str(arguments.get("query", ""))
        return ToolResult(self.name, f"Search completed for: {query}", {"results": []})

