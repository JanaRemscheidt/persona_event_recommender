"""
One-time batch script to enrich every event in the database with AI-generated features.

Usage:
    python scripts/enrich_events.py --openai-key <your-api-key>

Optional:
    python scripts/enrich_events.py --openai-key <your-api-key> --limit 10
    python scripts/enrich_events.py --openai-key <your-api-key> --dry-run
    python scripts/enrich_events.py --openai-key <your-api-key> --force
"""

import argparse
import importlib
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.event_scoring import SYSTEM_MESSAGE, build_event_prompt

DB_PATH = PROJECT_ROOT / "events.db"
BACKUP_DIR = PROJECT_ROOT / "data" / "enrichment_backups"


MAX_RETRIES = 3
def get_db_connection():
    """Create a database connection."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


build_prompt = build_event_prompt


def enrich_event(client, event_data: dict, model: str = "gpt-5.4") -> dict:
    """
    Ask OpenAI for feature scores for one event, with retry logic.

    The API call uses two messages:
    1. system message — defines the model's role (SYSTEM_MESSAGE constant).
    2. user message   — contains the event data and scoring instructions
                        (built by build_prompt).

    The response_format={"type": "json_object"} parameter forces the model
    to return valid JSON (no markdown wrapping, no extra text).
    """
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_MESSAGE},
                    {"role": "user", "content": build_prompt(event_data)},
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


def update_event(conn: sqlite3.Connection, event_id: str, event_data: dict) -> None:
    """Persist the enriched event back to the database."""
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE events SET data = ? WHERE id = ?",
        (json.dumps(event_data, ensure_ascii=False), event_id),
    )


def create_backup(rows) -> Path:
    """Write the original database rows to a timestamped JSONL backup file."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup_path = BACKUP_DIR / f"events_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"

    with backup_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps({"id": row["id"], "data": json.loads(row["data"])}, ensure_ascii=False))
            handle.write("\n")

    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser(description="One-time AI enrichment for all stored events")
    parser.add_argument("--openai-key", required=True, help="OpenAI API key")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for testing")
    parser.add_argument("--force", action="store_true", help="Re-enrich events that already have ai_features")
    parser.add_argument("--dry-run", action="store_true", help="Print prompt for first event and exit")
    parser.add_argument("--model", type=str, default="gpt-5.4", help="OpenAI model to use (default: gpt-5.4)")
    args = parser.parse_args()

    openai_module = importlib.import_module("openai")
    client = openai_module.OpenAI(api_key=args.openai_key)
    conn = get_db_connection()
    cursor = conn.cursor()

    query = "SELECT id, data FROM events ORDER BY start_date ASC"
    params = []
    if args.limit is not None and args.limit > 0:
        query += " LIMIT ?"
        params.append(args.limit)

    cursor.execute(query, params)
    rows = cursor.fetchall()

    # --- Dry-run mode: show the prompt for the first event and exit --------
    if args.dry_run:
        if not rows:
            print("No events found.")
            return
        first_event = json.loads(rows[0]["data"])
        print("=== SYSTEM MESSAGE ===")
        print(SYSTEM_MESSAGE)
        print("\n=== USER PROMPT ===")
        print(build_prompt(first_event))
        return

    backup_path = create_backup(rows)

    print(f"Found {len(rows)} events to enrich.")
    print(f"Backup written to: {backup_path}")
    if not args.force:
        print("Skipping events that already have ai_features (use --force to re-enrich).")

    enriched = 0
    skipped = 0
    errors = 0

    for index, row in enumerate(rows, start=1):
        event_data = json.loads(row["data"])
        title = event_data.get("name", "Ohne Titel")

        # Skip already-enriched events unless --force is set
        if not args.force and "ai_features" in event_data:
            skipped += 1
            continue

        print(f"[{index}/{len(rows)}] Enriching: {title}")

        try:
            enrichment = enrich_event(client, event_data, model=args.model)
            event_data["ai_features"] = enrichment
            update_event(conn, row["id"], event_data)
            enriched += 1
        except Exception as exc:
            print(f"  Skipped due to error: {exc}")
            errors += 1

    conn.commit()
    conn.close()
    print(f"\nDone. Enriched: {enriched} | Skipped (already had features): {skipped} | Errors: {errors}")


if __name__ == "__main__":
    main()