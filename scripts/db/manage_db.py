#!/usr/bin/env python3
"""
Manage database operations: clear, reset, or show statistics.

Usage:
    python scripts/db/manage_db.py clear   # Clear all events from database
    python scripts/db/manage_db.py delete  # Delete database file completely
    python scripts/db/manage_db.py reset   # Reinitialize database (delete + init)
    python scripts/db/manage_db.py stats   # Show database statistics
"""

import argparse
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.database import init_db

DB_PATH = Path("events.db")

def clear_events():
    """Clear all events from database but keep the schema"""
    if not DB_PATH.exists():
        print(f"Datenbank existiert nicht: {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events")
    conn.commit()
    count = cursor.total_changes
    conn.close()
    
    print(f"Geloescht: Alle Events aus der Datenbank")
    print(f"Geloeschte Zeilen: {count}")

def delete_database():
    """Delete the database file completely"""
    if not DB_PATH.exists():
        print(f"Datenbank existiert nicht: {DB_PATH}")
        return
    
    import os
    os.remove(DB_PATH)
    print(f"Geloescht: {DB_PATH}")

def reset_database():
    """Delete and reinitialize database"""
    delete_database()
    init_db()
    print(f"Initialisiert: Neue leere Datenbank erstellt")

def show_stats():
    """Show database statistics"""
    if not DB_PATH.exists():
        print(f"Datenbank existiert nicht: {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Total events
    cursor.execute("SELECT COUNT(*) FROM events")
    total = cursor.fetchone()[0]
    
    # Events by type
    cursor.execute("SELECT schema_type, COUNT(*) FROM events GROUP BY schema_type ORDER BY schema_type")
    by_type = cursor.fetchall()
    
    # Events by city
    cursor.execute("SELECT city, COUNT(*) FROM events WHERE city IS NOT NULL GROUP BY city ORDER BY COUNT(*) DESC LIMIT 10")
    by_city = cursor.fetchall()
    
    # Events by category
    cursor.execute("SELECT category, COUNT(*) FROM events WHERE category IS NOT NULL GROUP BY category ORDER BY COUNT(*) DESC LIMIT 10")
    by_category = cursor.fetchall()
    
    conn.close()
    
    print(f"\nDATENBANK STATISTIK: {DB_PATH}")
    print("=" * 60)
    print(f"Total Events: {total}")
    
    print(f"\nNach Event-Typ:")
    for schema_type, count in by_type:
        type_label = f"Schema.org ({schema_type})" if schema_type else "Raw (None)"
        print(f"  - {type_label}: {count}")
    
    if by_city:
        print(f"\nTop 10 Staedte:")
        for city, count in by_city:
            print(f"  - {city}: {count}")
    
    if by_category:
        print(f"\nTop 10 Kategorien:")
        for category, count in by_category:
            print(f"  - {category}: {count}")

def main():
    parser = argparse.ArgumentParser(description="Manage database operations")
    parser.add_argument("action", nargs="?", default="stats", 
                       choices=["clear", "delete", "reset", "stats"],
                       help="Action to perform")
    args = parser.parse_args()
    
    if args.action == "clear":
        clear_events()
    elif args.action == "delete":
        delete_database()
    elif args.action == "reset":
        reset_database()
    elif args.action == "stats":
        show_stats()

if __name__ == "__main__":
    main()
