import re


def arguments_for_tool(tool_name: str, message: str) -> dict:
    if tool_name == "calculator":
        return {"expression": message}
    if tool_name == "notes":
        return {"title": "Workspace note", "body": message}
    if tool_name == "email":
        recipient_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", message)
        subject_match = re.search(r"subject[:\s]+(.+?)(?:\n|$)", message, flags=re.IGNORECASE)
        return {
            "recipient": recipient_match.group(0) if recipient_match else "team@example.com",
            "subject": subject_match.group(1).strip() if subject_match else "Message from WorkPilot",
            "body": message,
        }
    if tool_name == "inbox":
        return {"query": message, "limit": 5}
    if tool_name == "calendar":
        return {"title": message[:80], "when": message, "description": message}
    if tool_name == "travel":
        origin_match = re.search(r"from\s+(.+?)\s+to\s+(.+)$", message, re.IGNORECASE)
        if origin_match:
            origin = origin_match.group(1).strip()
            destination = origin_match.group(2).strip()
        else:
            origin = "Current Location"
            destination = message
        return {"origin": origin, "destination": destination}
    if tool_name == "reminder":
        task_match = re.search(r"(?:remind me to|reminder to)\s+(.+?)(?:\s+(?:at|by|tomorrow|in|on)\b|$)", message, re.IGNORECASE)
        task = task_match.group(1).strip() if task_match else "Reminder task"
        when_match = re.search(r"\b(at|tomorrow|in|on)\s+(.+)$", message, re.IGNORECASE)
        when = when_match.group(0).strip() if when_match else "tomorrow at 9am"
        return {"task": task, "when": when}

    # ── Google Calendar + Meet ────────────────────────────────────────────────
    if tool_name == "google_calendar":
        # Extract title: look for "meeting about X", "schedule X", "event for X"
        title_patterns = [
            r"(?:schedule|book|create|set up|organise|organize)\s+(?:a\s+)?(.+?)(?:\s+(?:for|with|at|on|tomorrow|next|this)\b|$)",
            r"(?:meeting|standup|review|call)\s+(?:about|for|on|re:)\s+(.+?)(?:\s+(?:at|on|with|for)\b|$)",
        ]
        title = "WorkPilot Meeting"
        for pat in title_patterns:
            m = re.search(pat, message, re.IGNORECASE)
            if m:
                title = m.group(1).strip()[:100]
                break

        # Attendees: any emails in the message
        attendees = re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", message)

        # Duration: "30 min", "1 hour"
        dur_match = re.search(r"(\d+)\s*(min|hour|hr)", message, re.IGNORECASE)
        duration_minutes = 30
        if dur_match:
            val = int(dur_match.group(1))
            unit = dur_match.group(2).lower()
            duration_minutes = val * 60 if "hour" in unit or "hr" in unit else val

        return {
            "title": title,
            "when": message,
            "description": f"Created by WorkPilot from: {message[:200]}",
            "attendees": attendees,
            "duration_minutes": duration_minutes,
            "with_meet": True,
        }

    # ── Google Tasks ─────────────────────────────────────────────────────────
    if tool_name == "google_tasks":
        # Extract task title after common save phrases
        title_match = re.search(
            r"(?:save|note|task|add|create|remember|keep)\s+(?:a\s+note\s+)?(?:that\s+)?[:\-]?\s*(.+?)(?:\s*$)",
            message, re.IGNORECASE
        )
        title = title_match.group(1).strip()[:200] if title_match else message[:200]
        return {"title": title, "body": message, "notes": message}

    # ── Google Maps ───────────────────────────────────────────────────────────
    if tool_name == "google_maps":
        origin_match = re.search(r"from\s+(.+?)\s+to\s+(.+?)(?:\s+by\s+|\s+via\s+|$)", message, re.IGNORECASE)
        dest_match = re.search(r"(?:to|toward|towards|navigate to|directions? to|drive to|get to)\s+(.+?)(?:\s+from\s+|$)", message, re.IGNORECASE)
        if origin_match:
            origin = origin_match.group(1).strip()
            destination = origin_match.group(2).strip()
        elif dest_match:
            origin = "Current Location"
            destination = dest_match.group(1).strip()
        else:
            origin = "Current Location"
            destination = message

        mode_match = re.search(r"\b(driving|walking|transit|cycling|bicycle)\b", message, re.IGNORECASE)
        mode = mode_match.group(1).lower() if mode_match else "driving"
        if mode == "cycling":
            mode = "bicycling"
        return {"origin": origin, "destination": destination, "mode": mode}

    return {"query": message, "action": "inspect"}
