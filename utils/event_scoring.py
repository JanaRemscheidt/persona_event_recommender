"""Shared schema and prompt builder for event feature scoring."""

from __future__ import annotations

import json
from typing import Any


SCORING_SCHEMA = {
    "dimensions": {
        "audience": {
            "families": 0.0,
            "teenagers": 0.0,
            "young_adults": 0.0,
            "seniors": 0.0,
            "students": 0.0,
            "tourists": 0.0,
            "couples": 0.0,
            "singles": 0.0,
            "friends": 0.0,
            "locals": 0.0,
            "adults": 0.0,
        },
        "style": {
            "classic": 0.0,
            "contemporary": 0.0,
            "alternative": 0.0,
            "mainstream": 0.0,
            "minimalist": 0.0,
            "luxurious": 0.0,
        },
        "emotion": {
            "joyful": 0.0,
            "humorous": 0.0,
            "romantic": 0.0,
            "dramatic": 0.0,
            "melancholic": 0.0,
            "exciting": 0.0,
            "relaxing": 0.0,
        },
        "environment": {
            "urban": 0.0,
            "nature": 0.0,
            "historic": 0.0,
            "industrial": 0.0,
        },
        "activity": 0.0,
        "outdoor_affinity": 0.0,
        "social_distance": 0.0,
        "participation": 0.0,
        "vibes": {
            "instagrammable": 0.0,
            "spiritual": 0.0,
            "retro": 0.0,
            "futuristic": 0.0,
            "edgy": 0.0,
            "bohemian": 0.0,
            "surreal": 0.0,
            "elegant": 0.0,
            "mystical": 0.0,
            "playful": 0.0,
            "dark": 0.0,
            "raw": 0.0,
            "cozy": 0.0,
        },
    },
}

SCORING_SCHEMA_JSON = json.dumps(SCORING_SCHEMA, indent=2, ensure_ascii=False)

SYSTEM_MESSAGE = (
    "You are a cultural event analyst specializing in understanding what makes "
    "each event unique. Your job is to read an event's description, title, venue, "
    "and context, and distill its essence into a multi-dimensional feature profile. "
    "These profiles will be used to match events to people — so your scores should "
    "capture the character, atmosphere, and appeal of the event as precisely as possible. "
    "Always respond with valid JSON only — no markdown, no comments, no extra text."
)


def _extract_venue_name(event_data: dict[str, Any]) -> str:
    """Safely extract the venue name from nested location data."""
    location = event_data.get("location", {})
    if isinstance(location, dict):
        return location.get("name", "") or ""
    return ""


def _extract_performers(event_data: dict[str, Any]) -> str:
    """Extract performer names as a comma-separated string."""
    performer = event_data.get("performer")
    if not performer:
        return ""
    if isinstance(performer, list):
        names = [p.get("name", "") if isinstance(p, dict) else str(p) for p in performer]
        return ", ".join(n for n in names if n)
    if isinstance(performer, dict):
        return performer.get("name", "")
    return str(performer)


def build_event_prompt(event_data: dict[str, Any]) -> str:
    """
    Build the user-role prompt for one event.

    Only scoring-relevant fields are included to keep token usage low.
    The schema template at the bottom tells the model exactly what JSON
    structure to return.
    """
    title = event_data.get("name", "")
    event_type = event_data.get("@type", "Event")
    start_date = event_data.get("startDate", "")
    venue = _extract_venue_name(event_data)
    performers = _extract_performers(event_data)
    keywords = event_data.get("keywords", "")
    if isinstance(keywords, list):
        keywords = ", ".join(keywords)
    description = event_data.get("description", "")

    return f"""\
Distill the essence of this cultural event into a feature profile.

Ask yourself: What is this event really about? What kind of person would love it?
What atmosphere, energy, and emotions does it evoke? Then translate your understanding
into precise scores.

EVENT:
- Title: {title}
- Type: {event_type}
- Date: {start_date}
- Venue: {venue}
- Performers: {performers}
- Keywords: {keywords}
- Description:
{description}

SCORING GUIDE:
- Each score is a float between 0.0 and 1.0.
- 0.0 = this trait is completely absent or irrelevant for this event.
- 1.0 = this trait is a defining, dominant characteristic.

- Be discriminative — use the full range, but only when supported by the event.
- Use extreme values (0.0 or 1.0) when the evidence is strong.
- Avoid excessive clustering around the midpoint range (0.4–0.6) 
in order to preserve meaningful differentiation between entities.

DISTRIBUTION:
- Ensure a meaningful spread of values; not all features should be moderate.

AUDIENCE:
- Assign high values only to the primary target groups.
- Secondary audiences should be moderate.
- Irrelevant audiences should be clearly low.

CONSISTENCY:
- Features should form a coherent overall experience.
- Correlated features may align, but should not be mechanically identical.
- Unusual or contrasting combinations are allowed if they make sense.
- Score each feature independently; avoid copying values across dimensions.

SIMULATION:
- Imagine attending the event and form a concise mental model of the experience.
- Consider atmosphere, interaction, audience, and emotional tone.
- Use this mental model to guide the scoring.

ROBUSTNESS:
- Do not invent details that are not supported by the description or metadata.
- Focus on the core experience, not logistical details (e.g. opening hours, contact info).
- If uncertain, prefer moderate values over unsupported extremes.

SCALAR DIMENSIONS:
- activity: 0.0 = purely passive (watching/listening) → 1.0 = intense physical participation.
- outdoor_affinity: 0.0 = fully indoor → 1.0 = fully outdoor.
- social_distance: 0.0 = anonymous crowd experience → 1.0 = intimate personal interaction.
- participation: 0.0 = audience only → 1.0 = full audience involvement expected.

Return JSON matching this exact structure:
{SCORING_SCHEMA_JSON}"""
