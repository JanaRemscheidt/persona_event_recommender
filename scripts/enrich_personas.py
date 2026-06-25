"""
One-time batch script to enrich every persona with AI-generated features.

This script mirrors the structure of enrich_events.py but operates on personas.json.
Each persona is analyzed for its characteristic preferences, behavior, and tags,
and then scored across the same dimensions used for events (audience, style, emotion, etc.).
The new feature scores replace the existing feature_preferences, enabling consistent
feature-based matching between personas and events.

Usage:
    python scripts/enrich_personas.py --openai-key <your-api-key>

Optional:
    python scripts/enrich_personas.py --openai-key <your-api-key> --dry-run
    python scripts/enrich_personas.py --openai-key <your-api-key> --model gpt-4
"""

import argparse
import importlib
import json
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PERSONAS_PATH = PROJECT_ROOT / "personas.json"
BACKUP_DIR = PROJECT_ROOT / "data" / "enrichment_backups"

MAX_RETRIES = 3

# ---------------------------------------------------------------------------
# Scoring schema for AI-generated persona features
# Same structure as in enrich_events.py for consistency
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# System message for persona analysis
# ---------------------------------------------------------------------------
SYSTEM_MESSAGE = (
    "You are a cultural psychologist specializing in audience analysis and cultural preferences. "
    "Your job is to read a persona's profile, preferences, behavior, and characteristics, "
    "and translate them into a multi-dimensional feature profile that captures what kinds of events "
    "match their personality and interests. These profiles will be used to match personas to events — "
    "so your scores should reflect the persona's true preferences, aesthetic sensibilities, and values. "
    "Always respond with valid JSON only — no markdown, no comments, no extra text."
)


def load_personas() -> list:
    """Load personas from personas.json."""
    with open(PERSONAS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_personas(personas: list) -> None:
    """Save enriched personas back to personas.json."""
    with open(PERSONAS_PATH, "w", encoding="utf-8") as f:
        json.dump(personas, f, indent=2, ensure_ascii=False)


def build_prompt(persona_data: dict) -> str:
    """
    Build the user-role prompt for one persona.
    
    The prompt synthesizes all available information about the persona
    (preferences, behavior, tags) to guide the AI in generating representative feature scores.
    """

    display = persona_data.get("display", {})
    name = display.get("name", "Unknown")
    description = display.get("description", "")
    motivation = display.get("motivation", "")
    quote = display.get("quote", "")
    event_reflection = display.get("event_reflection", "")

    preferences = persona_data.get("preferences", {})
    liked_genres = preferences.get("liked_genres", [])
    disliked_genres = preferences.get("disliked_genres", [])

    recommendation_profile = persona_data.get("recommendation_profile", {})
    tags = recommendation_profile.get("tags", [])
    behavior = recommendation_profile.get("behavior", {})

    # Format behavior attributes
    behavior_str = json.dumps(behavior, indent=2, ensure_ascii=False)
    
    return f"""\
Analyze this cultural persona and create a comprehensive feature profile that captures \
what kinds of events align with their preferences, personality, and values.

Ask yourself: What is this person really seeking in cultural experiences? What atmosphere, \
aesthetics, and emotions resonate with them? What kinds of events would they actively seek out?

PERSONA PROFILE:
- Name: {name}
- Description: {description}
- Motivation: {motivation}
- Quote: {quote}
- Event Reflection: {event_reflection}
- Tags: {", ".join(tags)}

PREFERENCES:
- Liked Genres: {", ".join(liked_genres)}
- Disliked Genres: {", ".join(disliked_genres)}

BEHAVIOR & VALUES:
{behavior_str}

SCORING GUIDE:
- Each score is a float between 0.0 and 1.0.
- 0.0 = this persona completely rejects or is indifferent to this trait.
- 1.0 = this persona actively seeks out and loves this trait.

- Be discriminative — use the full range, but only when supported by the persona profile.
- Use extreme values (0.0 or 1.0) when the evidence is strong (e.g., explicit dislikes).
- Moderate values should dominate for traits that are neither central nor irrelevant.

DISTRIBUTION:
- Personas should have clearly differentiated profiles — avoid clustering most values around 0.4–0.6.
- Each persona should have several strong peaks (0.8+) and several clear lows (0.0–0.2).
- The profile should make it immediately obvious what kind of person this is.

CORE PRINCIPLE:
- Score based on cultural taste, atmosphere preference, emotional resonance, and desired experience.
- Do not treat the persona as a demographic classification task.
- Focus on what kinds of events feel attractive, comfortable, meaningful, or exciting to this persona.

AUDIENCE:
- Score audience dimensions based on the kinds of social environments and attendee mixes this persona feels comfortable in.
- Do not infer scores from demographic identity alone.
- Focus on the atmosphere and social setting the persona is likely to enjoy.

STYLE, EMOTION, ENVIRONMENT:
- Align these with the persona's genre preferences and aesthetic sensibilities.
- Infer style, emotional tone, and atmosphere preferences from:
    - the persona's motivations,
    - wording and emotional framing,
    - preferred genres,
    - social behavior,
    - and the kinds of experiences they seek.
- Correlated features may align, but should not be mechanically identical.

ACTIVITY, PARTICIPATION, SOCIAL_DISTANCE:
Please interpret these as:

- activity:
  0.0 = prefers calm, quiet, slow-paced environments
  1.0 = prefers energetic, stimulating, high-energy environments

- outdoor_affinity:
  0.0 = strongly prefers indoor settings
  1.0 = strongly prefers outdoor settings

- social_distance:
  0.0 = prefers anonymous, crowd-based, socially detached environments
  1.0 = prefers intimate, emotionally warm, personally connective environments

- participation:
  0.0 = prefers to observe passively without direct involvement
  1.0 = prefers active engagement, interaction, or audience participation

SIMULATION:
- Imagine this persona browsing a cultural calendar. What would they click on? What would they scroll past?
- Consider the atmosphere, interaction level, audience mix, and emotional tone they gravitate toward.
- Use this mental model to guide the scoring.

CONSISTENCY:
- Features should form a coherent personality profile.
- Unusual or contrasting combinations are allowed if they reflect the persona's complexity.
- Score each feature independently; avoid copying values across dimensions.

ROBUSTNESS:
- Do not project traits that are not supported by the persona's profile.
- If a dimension is ambiguous, prefer moderate values over unsupported extremes.
- Focus on the persona's core identity, not edge cases.

Return JSON matching this exact structure:
{SCORING_SCHEMA_JSON}"""


def enrich_persona(client, persona_data: dict, model: str = "gpt-5.5") -> dict:
    """
    Ask OpenAI for feature scores for one persona, with retry logic.
    """
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_MESSAGE},
                    {"role": "user", "content": build_prompt(persona_data)},
                ],
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or "{}"
            return json.loads(content)

        except Exception as exc:
            last_error = exc
            if attempt < MAX_RETRIES:
                wait = 2 ** attempt  # 2s, 4s
                print(f"    Retry {attempt}/{MAX_RETRIES} after error: {exc} (waiting {wait}s)")
                time.sleep(wait)

    raise last_error


def create_backup(personas: list) -> Path:
    """Write the original personas to a timestamped JSONL backup file."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup_path = BACKUP_DIR / f"personas_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"

    with backup_path.open("w", encoding="utf-8") as handle:
        for persona in personas:
            handle.write(json.dumps(persona, ensure_ascii=False))
            handle.write("\n")

    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser(description="One-time AI enrichment for all personas")
    parser.add_argument("--openai-key", required=True, help="OpenAI API key")

    parser.add_argument("--dry-run", action="store_true", help="Print prompt for first persona and exit")
    parser.add_argument("--model", type=str, default="gpt-5.5", help="OpenAI model to use (default: gpt-5.5)")
    args = parser.parse_args()

    openai_module = importlib.import_module("openai")
    client = openai_module.OpenAI(api_key=args.openai_key)

    personas = load_personas()
    
    # --- Dry-run mode: show the prompt for the first persona and exit --------
    if args.dry_run:
        if not personas:
            print("No personas found.")
            return
        first_persona = personas[0]
        print("=== SYSTEM MESSAGE ===")
        print(SYSTEM_MESSAGE)
        print("\n=== USER PROMPT ===")
        print(build_prompt(first_persona))
        return

    backup_path = create_backup(personas)

    print(f"Found {len(personas)} personas to enrich.")
    print(f"Backup written to: {backup_path}")
    print("Warning: feature_preferences will be replaced with new AI-generated features.")

    enriched = 0
    errors = 0

    for index, persona in enumerate(personas, start=1):
        name = persona.get("display", {}).get("name", "Unknown")

        print(f"[{index}/{len(personas)}] Enriching: {name}")

        try:
            enrichment = enrich_persona(client, persona, model=args.model)
            # Replace old feature_preferences with new AI-generated features
            persona["feature_preferences"] = enrichment["dimensions"]
            enriched += 1
        except Exception as exc:
            print(f"  Skipped due to error: {exc}")
            errors += 1

    save_personas(personas)
    print(f"\nDone. Enriched: {enriched} | Errors: {errors}")


if __name__ == "__main__":
    main()
