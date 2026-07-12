from datetime import datetime

from pydantic import BaseModel


class NoteOut(BaseModel):
    id: str
    title: str
    body: str
    created_at: datetime


class CalendarEventOut(BaseModel):
    id: str
    title: str
    description: str
    starts_at: datetime
    ends_at: datetime
    location: str | None
    attendees: list[str]
    ics_path: str


class InboxMessageOut(BaseModel):
    subject: str
    sender: str
    date: str
    preview: str


class WorkspaceOverviewOut(BaseModel):
    documents: int
    notes: list[NoteOut]
    upcoming_events: list[CalendarEventOut]
    inbox: list[InboxMessageOut]
    suggested_actions: list[str]
    configured: dict[str, bool]
    active_provider: str
