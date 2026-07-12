from typing import Any

from app.services.inbox_service import InboxService
from app.tools.base import Tool, ToolResult


class InboxTool(Tool):
    name = "inbox"
    description = "Read recent inbox messages and identify likely follow-ups without sending email."

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        limit = int(arguments.get("limit", 5))
        service = InboxService()
        messages = await service.recent(limit=limit)
        if not messages:
            return ToolResult(
                self.name,
                "Inbox is not configured or no recent messages were available. No email was sent.",
                {"messages": [], "followups": []},
            )

        followups: list[str] = []
        lines: list[str] = []
        for item in messages:
            line = f"- {item.subject} from {item.sender}: {item.preview[:140]}"
            lines.append(line)
            text = f"{item.subject} {item.preview}".lower()
            if any(keyword in text for keyword in ["interview", "job", "schedule", "meeting", "action", "deadline", "security"]):
                followups.append(f"Review: {item.subject} from {item.sender}")

        if not followups:
            followups.append("No urgent follow-up detected from the recent inbox sample.")

        output = (
            "Recent inbox reviewed. No email was sent.\n\n"
            "Messages:\n"
            + "\n".join(lines)
            + "\n\nSuggested follow-ups:\n"
            + "\n".join(f"- {item}" for item in followups)
        )
        return ToolResult(self.name, output, {"messages": [item.model_dump() for item in messages], "followups": followups})

