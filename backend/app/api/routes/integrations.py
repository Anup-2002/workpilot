import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import current_user_id
from app.config.settings import settings
from app.core.database import get_session
from app.repositories.integration_repository import CalendarEventRepository
from app.repositories.document_repository import DocumentRepository
from app.repositories.note_repository import NoteRepository
from app.schemas.integration import CalendarEventOut, NoteOut, WorkspaceOverviewOut
from app.services.inbox_service import InboxService

router = APIRouter(tags=["integrations"])


# ── Local integrations ────────────────────────────────────────────────────────

@router.get("/notes", response_model=list[NoteOut])
async def list_notes(session: AsyncSession = Depends(get_session), user_id: str = Depends(current_user_id)):
    return await NoteRepository(session).list_for_user(user_id)


@router.get("/calendar/events", response_model=list[CalendarEventOut])
async def list_calendar_events(session: AsyncSession = Depends(get_session), user_id: str = Depends(current_user_id)):
    events = await CalendarEventRepository(session).list_for_user(user_id)
    return [
        CalendarEventOut(
            id=event.id,
            title=event.title,
            description=event.description,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            location=event.location,
            attendees=json.loads(event.attendees),
            ics_path=event.ics_path,
        )
        for event in events
    ]


@router.get("/calendar/events/{event_id}/ics")
async def download_calendar_event(
    event_id: str,
    session: AsyncSession = Depends(get_session),
    user_id: str = Depends(current_user_id),
):
    event = await CalendarEventRepository(session).get_for_user(user_id, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Calendar event not found")
    path = Path(event.ics_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Calendar file not found")
    return FileResponse(path, media_type="text/calendar", filename=f"{event.title}.ics")


@router.get("/workspace/overview", response_model=WorkspaceOverviewOut)
async def workspace_overview(session: AsyncSession = Depends(get_session), user_id: str = Depends(current_user_id)):
    documents = await DocumentRepository(session).list_for_user(user_id)
    notes = await NoteRepository(session).list_for_user(user_id)
    events = await CalendarEventRepository(session).list_for_user(user_id)
    inbox_service = InboxService()
    try:
        inbox = await inbox_service.recent(limit=5)
    except Exception:
        inbox = []
    upcoming = [
        CalendarEventOut(
            id=event.id,
            title=event.title,
            description=event.description,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            location=event.location,
            attendees=json.loads(event.attendees),
            ics_path=event.ics_path,
        )
        for event in events[:5]
    ]
    latest_notes = [NoteOut(id=note.id, title=note.title, body=note.body, created_at=note.created_at) for note in notes[:5]]
    suggested = [
        "Give me a morning briefing from inbox, calendar, notes, and documents",
        "Find follow-ups in recent email and create tasks",
        "Summarize current documents and save action items as notes",
    ]
    if documents:
        suggested.insert(0, f"Analyze {documents[0].filename} and create next steps")
    if upcoming:
        suggested.insert(0, f"Prepare me for {upcoming[0].title}")
    return WorkspaceOverviewOut(
        documents=len(documents),
        notes=latest_notes,
        upcoming_events=upcoming,
        inbox=inbox,
        suggested_actions=suggested[:5],
        configured={
            "smtp": bool(settings.smtp_host and settings.smtp_username and settings.smtp_password),
            "imap": inbox_service.is_configured(),
            "openai": bool(settings.openai_api_key),
            "gemini": bool(settings.gemini_api_key),
        },
        active_provider=settings.llm_provider,
    )


# ── Google integrations ───────────────────────────────────────────────────────

@router.get("/google/status")
async def google_integration_status():
    """
    Return which Google services are connected.
    Does not require auth — safe to call from the frontend status panel.
    """
    from app.services.google_auth import is_configured as google_auth_ok
    from app.services.google_maps_service import is_configured as maps_ok

    google_connected = google_auth_ok()
    return {
        "google_calendar": google_connected,
        "google_meet": google_connected,   # Meet is part of Calendar API
        "google_tasks": google_connected,
        "google_maps": maps_ok(),
        "oauth_configured": bool(settings.google_credentials_json),
        "token_exists": google_connected,
        "maps_key_configured": bool(settings.google_maps_api_key),
    }


@router.get("/google/calendar/events")
async def list_google_calendar_events(
    max_results: int = 10,
    user_id: str = Depends(current_user_id),
):
    """List upcoming events directly from Google Calendar."""
    from app.services import google_calendar_service
    from app.services.google_auth import is_configured as google_auth_ok

    if not google_auth_ok():
        return {"events": [], "connected": False, "message": "Google Calendar not connected. Add GOOGLE_CREDENTIALS_JSON to .env."}
    events = await google_calendar_service.list_events(max_results=max_results)
    return {"events": events, "connected": True}


@router.get("/google/tasks")
async def list_google_tasks(
    max_results: int = 20,
    user_id: str = Depends(current_user_id),
):
    """List tasks from Google Tasks."""
    from app.services import google_tasks_service
    from app.services.google_auth import is_configured as google_auth_ok

    if not google_auth_ok():
        return {"tasks": [], "connected": False, "message": "Google Tasks not connected. Add GOOGLE_CREDENTIALS_JSON to .env."}
    tasks = await google_tasks_service.list_tasks(max_results=max_results)
    return {"tasks": tasks, "connected": True}
