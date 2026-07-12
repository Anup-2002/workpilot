"""
Google Maps Directions service.

Calls the Google Maps Directions API to get real distance, duration, and
turn-by-turn route summaries.  Falls back gracefully when no API key is set.

All HTTP calls use httpx and are fully async.
"""

from __future__ import annotations

import os
import logging
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()

_DIRECTIONS_URL = "https://maps.googleapis.com/maps/api/directions/json"
_STATIC_MAP_URL = "https://maps.googleapis.com/maps/api/staticmap"
_GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"


def _api_key() -> str | None:
    return os.getenv("GOOGLE_MAPS_API_KEY", "").strip() or None


async def get_directions(
    origin: str,
    destination: str,
    mode: str = "driving",
) -> dict[str, Any]:
    """
    Return real directions between origin and destination.

    Returns a dict with keys:
      - distance_text, distance_m
      - duration_text, duration_s
      - steps: list of {instruction, distance}
      - maps_url: clickable Google Maps link
      - static_map_url: embeddable 600x300 map image URL (if API key available)
      - error: present only on failure
    """
    import urllib.parse

    key = _api_key()
    maps_url = (
        f"https://www.google.com/maps/dir/?api=1"
        f"&origin={urllib.parse.quote(origin)}"
        f"&destination={urllib.parse.quote(destination)}"
        f"&travelmode={mode}"
    )

    if not key:
        return {
            "distance_text": "Unknown (no API key)",
            "duration_text": "Unknown (no API key)",
            "steps": [],
            "maps_url": maps_url,
            "static_map_url": None,
            "configured": False,
        }

    params = {
        "origin": origin,
        "destination": destination,
        "mode": mode,
        "key": key,
        "language": "en",
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(_DIRECTIONS_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        logger.error("google_maps: directions request failed", error=str(exc))
        return {"error": str(exc), "maps_url": maps_url, "configured": True}

    if data.get("status") != "OK":
        return {
            "error": data.get("status", "UNKNOWN_ERROR"),
            "maps_url": maps_url,
            "configured": True,
        }

    route = data["routes"][0]
    leg = route["legs"][0]
    distance_text = leg["distance"]["text"]
    distance_m = leg["distance"]["value"]
    duration_text = leg["duration"]["text"]
    duration_s = leg["duration"]["value"]

    # Extract human-readable steps (strip HTML tags)
    import re
    steps = []
    for step in leg.get("steps", [])[:10]:
        raw_instruction = step.get("html_instructions", "")
        clean = re.sub(r"<[^>]+>", " ", raw_instruction).strip()
        clean = re.sub(r"\s+", " ", clean)
        steps.append({
            "instruction": clean,
            "distance": step["distance"]["text"],
        })

    # Static map with route overlay
    static_map_url = (
        f"{_STATIC_MAP_URL}?size=600x300&maptype=roadmap"
        f"&markers=color:green|label:A|{urllib.parse.quote(origin)}"
        f"&markers=color:red|label:B|{urllib.parse.quote(destination)}"
        f"&key={key}"
    )
    # Encode the polyline for the route
    polyline = route.get("overview_polyline", {}).get("points", "")
    if polyline:
        static_map_url += f"&path=enc:{urllib.parse.quote(polyline)}"

    return {
        "distance_text": distance_text,
        "distance_m": distance_m,
        "duration_text": duration_text,
        "duration_s": duration_s,
        "steps": steps,
        "maps_url": maps_url,
        "static_map_url": static_map_url,
        "configured": True,
        "summary": route.get("summary", ""),
    }


def is_configured() -> bool:
    return bool(_api_key())
