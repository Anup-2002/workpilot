import re
from collections.abc import Iterable


def select_tools(message: str, available_tools: Iterable[str]) -> list[str]:
    text = message.lower()
    available = set(available_tools)
    selected: list[str] = []

    wants_send_email = bool(re.search(r"\b(send|draft|compose|reply)\b.*\b(email|mail)\b|\bemail\s+to\b", text))
    wants_read_inbox = any(
        phrase in text
        for phrase in ["inbox", "recent email", "recent mail", "follow-up", "follow up", "morning briefing"]
    )
    if wants_read_inbox and "inbox" in available:
        selected.append("inbox")
    if wants_send_email and "email" in available:
        selected.append("email")

    for name in available:
        if name in {"email", "inbox"}:
            continue
        if re.search(rf"\b{re.escape(name)}\b", text):
            selected.append(name)

    if re.search(r"\d+\s*[-+*/]\s*\d+", text) and "calculator" in available:
        selected.append("calculator")

    # Google Calendar + Meet
    wants_gcal = any(p in text for p in [
        "google calendar", "schedule a meeting", "create an event", "add to calendar",
        "book a meeting", "set up a meeting", "google meet", "meet link", "video call",
        "standup", "stand-up", "team meeting", "sync meeting",
    ])
    if (wants_gcal or "schedule" in text or "meeting" in text) and "google_calendar" in available:
        selected.append("google_calendar")
    elif ("schedule" in text or "meeting" in text) and "calendar" in available:
        selected.append("calendar")

    # Google Tasks (notes/to-dos)
    wants_gtasks = any(p in text for p in [
        "google tasks", "google keep", "add to tasks", "save to google",
        "create a task", "add a task", "google note",
    ])
    if (wants_gtasks or "note" in text or "save it" in text or "task" in text) and "google_tasks" in available:
        selected.append("google_tasks")
    elif ("note" in text or "save it" in text) and "notes" in available:
        selected.append("notes")

    # Google Maps (real directions)
    wants_gmaps = any(p in text for p in [
        "google maps", "how far", "how long to", "directions to", "route to",
        "how do i get", "navigate to", "drive to", "commute to",
    ])
    if (wants_gmaps or "travel" in text or "route" in text or "map" in text or "direction" in text) and "google_maps" in available:
        selected.append("google_maps")
    elif ("travel" in text or "route" in text or "map" in text or "direction" in text) and "travel" in available:
        selected.append("travel")

    if ("remind" in text or "reminder" in text or "alarm" in text) and "reminder" in available:
        selected.append("reminder")

    return list(dict.fromkeys(selected))

