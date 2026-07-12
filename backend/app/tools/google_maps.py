"""
Google Maps tool for the LangGraph agent.

Fetches real route directions (distance, duration, step-by-step) via the
Google Maps Directions API.  Falls back to the existing TravelTool (URL-only)
when no API key is configured.
"""

from __future__ import annotations

import re
from typing import Any

import structlog

from app.services.google_maps_service import get_directions, is_configured as maps_is_configured
from app.tools.base import Tool, ToolResult

logger = structlog.get_logger()


class GoogleMapsTool(Tool):
    name = "google_maps"
    description = (
        "Get real driving/transit/walking directions between two places using Google Maps. "
        "Returns distance, travel time, and step-by-step route instructions. "
        "Use for travel plans, commutes, or location queries."
    )

    async def run(self, user_id: str, arguments: dict[str, Any]) -> ToolResult:
        origin = str(arguments.get("origin", "Current Location")).strip()
        destination = str(arguments.get("destination", "")).strip()
        mode = str(arguments.get("mode", "driving")).lower()
        if mode not in ("driving", "walking", "transit", "bicycling"):
            mode = "driving"

        if not destination:
            return ToolResult(self.name, "Please specify a destination.", {})

        data = await get_directions(origin=origin, destination=destination, mode=mode)

        if "error" in data:
            return ToolResult(
                self.name,
                f"Google Maps error: {data['error']}\n[Open Maps]({data.get('maps_url', '')})",
                data,
            )

        steps_text = ""
        if data.get("steps"):
            steps_text = "\n\n**Route Steps:**\n" + "\n".join(
                f"{i+1}. {step['instruction']} *(~{step['distance']})*"
                for i, step in enumerate(data["steps"])
            )

        configured_note = "" if data.get("configured") else "\n\n⚠️ *Add GOOGLE_MAPS_API_KEY for real-time data.*"

        map_img = ""
        if data.get("static_map_url"):
            map_img = f"\n\n![Route Map]({data['static_map_url']})"

        output = (
            f"🗺️ **{origin}** → **{destination}**"
            f"\n📏 Distance: **{data['distance_text']}**"
            f"\n⏱️ Duration: **{data['duration_text']}**"
            f"\n🛣️ Via: {data.get('summary', 'Main route')}"
            f"\n\n[🔗 Open in Google Maps]({data['maps_url']})"
            f"{steps_text}"
            f"{map_img}"
            f"{configured_note}"
        )

        return ToolResult(self.name, output, data)
