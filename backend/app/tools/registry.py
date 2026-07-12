import structlog
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from tenacity import retry, stop_after_attempt, wait_exponential
from langchain_core.tools import StructuredTool

from app.tools.base import Tool, ToolResult
from app.tools.calculator import CalculatorTool
from app.tools.calendar import CalendarTool
from app.tools.document import DocumentTool
from app.tools.email import EmailTool
from app.tools.inbox import InboxTool
from app.tools.notes import NotesTool
from app.tools.search import SearchTool
from app.tools.travel import TravelTool
from app.tools.reminder import ReminderTool
from app.tools.google_calendar import GoogleCalendarTool
from app.tools.google_tasks import GoogleTasksTool
from app.tools.google_maps import GoogleMapsTool

logger = structlog.get_logger()

# ── Pydantic Schemas for Tools ───────────────────────────────────────────────

class CalculatorSchema(BaseModel):
    expression: str = Field(description="Math expression to evaluate, e.g., '2 + 2 * 3'")

class EmailSchema(BaseModel):
    to: str = Field(description="Email address of the recipient")
    subject: str = Field(description="Subject line")
    body: str = Field(description="Body of the email")

class InboxSchema(BaseModel):
    limit: int = Field(default=5, description="Number of recent emails to read")

class CalendarSchema(BaseModel):
    title: str = Field(description="Event title")
    description: str = Field(default="", description="Event description")
    when: str = Field(description="Time of the event (e.g., 'tomorrow 10am', '2024-05-10T15:00:00Z')")
    duration_minutes: int = Field(default=30, description="Duration in minutes")

class SearchSchema(BaseModel):
    query: str = Field(description="Search query to execute against the knowledge base")

class NotesSchema(BaseModel):
    title: str = Field(description="Title of the note")
    body: str = Field(description="Content of the note")

class DocumentSchema(BaseModel):
    action: str = Field(description="Action to perform on the document (e.g., 'summarize', 'extract')")

class TravelSchema(BaseModel):
    origin: str = Field(description="Starting location")
    destination: str = Field(description="Ending location")

class ReminderSchema(BaseModel):
    title: str = Field(description="What to remind the user about")
    delay_minutes: int = Field(default=15, description="Minutes from now to trigger the reminder")

class GoogleCalendarSchema(BaseModel):
    title: str = Field(description="Event title")
    description: str = Field(default="", description="Event description")
    when: str = Field(description="Time of the event (e.g., 'tomorrow 10am')")
    duration_minutes: int = Field(default=30, description="Duration in minutes")
    location: str | None = Field(default=None, description="Event location")
    attendees: str | None = Field(default=None, description="Comma separated list of attendee emails")
    with_meet: bool = Field(default=True, description="Whether to include a Google Meet link")

class GoogleTasksSchema(BaseModel):
    title: str = Field(description="Title of the task")
    body: str = Field(default="", description="Notes or details for the task")

class GoogleMapsSchema(BaseModel):
    origin: str = Field(description="Starting address or location")
    destination: str = Field(description="Destination address or location")

# ─────────────────────────────────────────────────────────────────────────────

class ToolRegistry:
    def __init__(self, session: AsyncSession):
        self.session = session
        self._tools_map: dict[str, tuple[Tool, type[BaseModel]]] = {
            "calculator": (CalculatorTool(), CalculatorSchema),
            "email": (EmailTool(session), EmailSchema),
            "inbox": (InboxTool(), InboxSchema),
            "calendar": (CalendarTool(session), CalendarSchema),
            "search": (SearchTool(), SearchSchema),
            "notes": (NotesTool(session), NotesSchema),
            "document": (DocumentTool(), DocumentSchema),
            "travel": (TravelTool(), TravelSchema),
            "reminder": (ReminderTool(session), ReminderSchema),
            "google_calendar": (GoogleCalendarTool(), GoogleCalendarSchema),
            "google_tasks": (GoogleTasksTool(), GoogleTasksSchema),
            "google_maps": (GoogleMapsTool(), GoogleMapsSchema),
        }

    def get_langchain_tools(self) -> list[StructuredTool]:
        """Convert all workspace tools into LangChain StructuredTools for the LLM."""
        lc_tools = []
        for name, (tool, schema) in self._tools_map.items():
            
            # Create a closure that binds `user_id` context
            def _create_runner(t=tool):
                async def _run_tool(*args, **kwargs) -> str:
                    # In a real deployed app, user_id would be injected from request context.
                    # For this demo, we assume a static user_id for the ReAct loop since 
                    # LangGraph tool node doesn't natively pass user_id without state injection.
                    user_id = "user_123"
                    try:
                        result = await self.execute(t.name, user_id, kwargs)
                        return result.output
                    except Exception as e:
                        logger.error(f"tool.error.{t.name}", error=str(e))
                        return f"Error executing {t.name}: {e}"
                return _run_tool

            lc_tool = StructuredTool.from_function(
                func=None,
                coroutine=_create_runner(),
                name=tool.name,
                description=tool.description,
                args_schema=schema,
            )
            lc_tools.append(lc_tool)
        return lc_tools

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=0.1, max=1))
    async def execute(self, name: str, user_id: str, arguments: dict) -> ToolResult:
        logger.info("tool.execute", tool=name)
        tool = self._tools_map[name][0]
        result = await tool.run(user_id, arguments)
        logger.info("tool.complete", tool=name)
        return result
