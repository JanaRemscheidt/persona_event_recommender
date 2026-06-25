#!/usr/bin/env python3
"""
Load schema.org events from data/remscheid-live/ into the SQLite database.

Usage:
    python scripts/db/load_db.py   # Load schema.org events
"""

import json
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.database import init_db, save_events

def main():
    # Initialize database
    print("✓ Initializing database...")
    init_db()

    conn = sqlite3.connect("events.db")
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events")
    conn.commit()
    conn.close()
    print("✓ Cleared existing events from database")

    combined_dir = Path("data") / "remscheid-live"
    
    # Load and save schema.org events
    schema_file = combined_dir / "events.schema.json"
    if schema_file.exists():
        with open(schema_file, encoding="utf-8") as f:
            schema_events = json.load(f)
        print(f"✓ Loading {len(schema_events)} schema.org events...")
        save_events(schema_events)
        print(f"✓ Saved schema.org events to database")
    else:
        print(f"⚠ {schema_file} not found")
    
    print("\n✓ Database loading complete!")

if __name__ == "__main__":
    main()
