import datetime
import json
import re
import sqlite3
from pathlib import Path

DB_PATH = Path("events.db")


# --------------------------------------------------
# Init DB
# --------------------------------------------------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id TEXT PRIMARY KEY,
        title TEXT,
        start_date TEXT,
        end_date TEXT,
        city TEXT,
        venue TEXT,
        category TEXT,
        schema_type TEXT,
        opening_hours TEXT,
        opening_hours_spec TEXT,
        url TEXT,
        data TEXT
    )
    """)

    # Indexe für Performance
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_start_date ON events(start_date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_city ON events(city)")

    cursor.execute("PRAGMA table_info(events)")
    existing_columns = {row[1] for row in cursor.fetchall()}

    if "opening_hours_spec" not in existing_columns:
        cursor.execute("ALTER TABLE events ADD COLUMN opening_hours_spec TEXT")

        if "opening_hours_specification" in existing_columns:
            cursor.execute("""
            UPDATE events
            SET opening_hours_spec = opening_hours_specification
            WHERE opening_hours_spec IS NULL
              AND opening_hours_specification IS NOT NULL
            """)

    conn.commit()
    conn.close()


# --------------------------------------------------
# Event ID erzeugen
# --------------------------------------------------
def generate_event_id(event: dict) -> str:
    # Beste Option: URL
    if event.get("url"):
        return event["url"]

    # Fallback
    return f"{event.get('title')}_{event.get('date')}_{event.get('venue_name')}"


# --------------------------------------------------
# Events speichern (Upsert)
# --------------------------------------------------
def save_events(events: list):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    for event in events:
        # Only save schema.org format events (check for @type field, not specific value)
        if "@type" not in event:
            continue  # Skip raw format events (which don't have @type)
        
        # Schema.org format (could be Event, MusicEvent, ExhibitionEvent, etc.)
        schema_id = event.get("@id") or event.get("url")
        unique_id = f"schema:{schema_id}" if schema_id else None
        
        title = event.get("name")
        start_date = event.get("startDate")
        end_date = event.get("endDate")
        
        location = event.get("location", {})
        if isinstance(location, dict):
            city = location.get("address", {}).get("addressLocality") if isinstance(location.get("address"), dict) else None
            venue = location.get("name")
        else:
            city = None
            venue = None
        
        category = None  # Schema.org doesn't have category
        schema_type = event.get("@type")  # Store the actual event subtype
        url = event.get("url")
        data = json.dumps(event, ensure_ascii=False)

        # Extract opening hours fields (store as text/JSON)
        opening_hours = None
        opening_hours_spec = None
        if "openingHours" in event:
            oh = event.get("openingHours")
            if isinstance(oh, str):
                opening_hours = oh
            else:
                try:
                    opening_hours = json.dumps(oh, ensure_ascii=False)
                except Exception:
                    opening_hours = str(oh)

        if "openingHoursSpecification" in event:
            try:
                opening_hours_spec = json.dumps(event.get("openingHoursSpecification"), ensure_ascii=False)
            except Exception:
                opening_hours_spec = str(event.get("openingHoursSpecification"))

        if opening_hours is None and opening_hours_spec is None:
            opening_hours = "immer geöffnet"

        if unique_id:
            cursor.execute("""
            INSERT INTO events (
                id, title, start_date, end_date,
                city, venue, category, schema_type,
                url, opening_hours, opening_hours_spec, data
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                start_date=excluded.start_date,
                end_date=excluded.end_date,
                city=excluded.city,
                venue=excluded.venue,
                category=excluded.category,
                schema_type=excluded.schema_type,
                url=excluded.url,
                opening_hours=excluded.opening_hours,
                opening_hours_spec=excluded.opening_hours_spec,
                data=excluded.data
            """, (
                unique_id,
                title,
                start_date,
                end_date,
                city,
                venue,
                category,
                schema_type,
                url,
                opening_hours,
                opening_hours_spec,
                data
            ))

    conn.commit()
    conn.close()


def _normalize_date_value(value: object) -> str:
    if not value:
        return ""
    text = str(value)
    return text[:10]


def _normalize_text_value(value: object) -> str:
    if not value:
        return ""

    text = str(value).lower()
    return (
        text.replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )


def _weekday_index_from_date_value(value: object):
    date_value = _normalize_date_value(value)
    if not date_value:
        return None

    try:
        parsed = datetime.date.fromisoformat(date_value)
    except ValueError:
        return None

    return (parsed.weekday() + 1) % 7


def _weekday_in_range(weekday: int, start_weekday: int, end_weekday: int) -> bool:
    if start_weekday <= end_weekday:
        return start_weekday <= weekday <= end_weekday

    return weekday >= start_weekday or weekday <= end_weekday


DAY_TOKEN_PATTERN = r"(?:mo(?:ntag)?|di(?:enstag)?|mi(?:ttwoch)?|do(?:nnerstag)?|fr(?:eitag)?|sa(?:mstag)?|so(?:nntag)?)"
DAY_TOKEN_TO_INDEX = {
    "mo": 1,
    "montag": 1,
    "di": 2,
    "dienstag": 2,
    "mi": 3,
    "mittwoch": 3,
    "do": 4,
    "donnerstag": 4,
    "fr": 5,
    "freitag": 5,
    "sa": 6,
    "samstag": 6,
    "so": 0,
    "sonntag": 0,
}


def _day_token_to_index(token: str):
    return DAY_TOKEN_TO_INDEX.get(token)


def _description_suggests_open_on_date(description: object, target_date: str) -> bool:
    weekday = _weekday_index_from_date_value(target_date)
    if weekday is None:
        return False

    text = _normalize_text_value(description)
    if not text:
        return False

    has_opening_hint = any(
        hint in text for hint in ("oeffnungszeiten", "offnungszeiten", "oeffnungszeit", "oeffnungs")
    )
    has_recurring_hint = "jeden " in text
    if not has_opening_hint and not has_recurring_hint:
        return False

    for match in re.finditer(rf"\bjeden\s+({DAY_TOKEN_PATTERN})\b", text):
        day_token = _day_token_to_index(match.group(1))
        if day_token == weekday:
            return True

    for match in re.finditer(rf"\b({DAY_TOKEN_PATTERN})\s*[-–/]\s*({DAY_TOKEN_PATTERN})\b", text):
        start_weekday = _day_token_to_index(match.group(1))
        end_weekday = _day_token_to_index(match.group(2))
        if start_weekday is None or end_weekday is None:
            continue
        if _weekday_in_range(weekday, start_weekday, end_weekday):
            return True

    return False


def event_occurs_on_date(event: dict, date: str) -> bool:
    target_date = _normalize_date_value(date)
    if not target_date:
        return False

    start_date = event.get("startDate") or event.get("date_start") or event.get("date")
    end_date = event.get("endDate") or event.get("date_end")

    # Interpret explicit textual fallback "immer geöffnet" as open on any queried weekday
    opening_field = event.get("openingHours") or event.get("opening_hours")
    if isinstance(opening_field, str):
        if _normalize_text_value(opening_field) == "immer geoeffnet":
            # Respect start/end date range if present
            if start_date and end_date:
                if _normalize_date_value(start_date) <= target_date <= _normalize_date_value(end_date):
                    return True
                return False
            return True
    # Types that usually represent institutions/venues open on regular days
    MUSEUM_LIKE_TYPES = {"Museum", "ExhibitionEvent", "Exhibition", "Place", "TouristAttraction", "VisualArtsEvent"}

    occurrences = event.get("occurrences")
    if isinstance(occurrences, list):
        for occurrence in occurrences:
            if not isinstance(occurrence, dict):
                continue

            start_date = occurrence.get("date_start") or occurrence.get("startDate") or occurrence.get("date")
            end_date = occurrence.get("date_end") or occurrence.get("endDate") or occurrence.get("date")

            if start_date and end_date:
                if _normalize_date_value(start_date) <= target_date <= _normalize_date_value(end_date):
                    return True
            elif start_date and _normalize_date_value(start_date) == target_date:
                return True

    # If the event has no explicit opening hours fields, and looks like a museum/exhibition/place,
    # assume it's open every weekday when the event has no per-day schedule (i.e. no occurrences and no openingHours).
    has_opening = (
        "openingHours" in event
        or "openingHoursSpecification" in event
        or event.get("openingHours")
        or event.get("openingHoursSpecification")
    )

    has_dates = bool(occurrences) or bool(event.get("startDate")) or bool(event.get("endDate")) or bool(event.get("date"))

    event_type = event.get("@type")
    if isinstance(event_type, list):
        is_museum_like = any(t in MUSEUM_LIKE_TYPES for t in event_type if isinstance(t, str))
    else:
        is_museum_like = isinstance(event_type, str) and event_type in MUSEUM_LIKE_TYPES

    location_name = None
    if isinstance(event.get("location"), dict):
        location_name = (event.get("location") or {}).get("name", "")

    description = event.get("description", "") or ""

    if not has_opening and is_museum_like and (not has_dates or (has_dates and (event.get("startDate") or event.get("endDate")))):
        # If the event has start/end dates, only consider within that range (existing checks above already handle ranges).
        # If there are no explicit dates, treat it as open on any queried date.
        if not has_dates:
            return True

    start_date = event.get("startDate") or event.get("date_start") or event.get("date")
    end_date = event.get("endDate") or event.get("date_end")

    if start_date and end_date:
        if _normalize_date_value(start_date) <= target_date <= _normalize_date_value(end_date):
            return True
    if start_date:
        if _normalize_date_value(start_date) == target_date:
            return True

    if start_date and end_date:
        if not (_normalize_date_value(start_date) <= target_date <= _normalize_date_value(end_date)):
            return False

    if _description_suggests_open_on_date(event.get("description"), target_date):
        return True

    return False


# --------------------------------------------------
# Abfragen
# --------------------------------------------------
def get_all_events(limit=50):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT title, start_date, city, venue
    FROM events
    ORDER BY start_date ASC
    LIMIT ?
    """, (limit,))

    rows = cursor.fetchall()
    conn.close()
    return rows


def get_events_by_city(city: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT title, start_date, venue
    FROM events
    WHERE city = ?
    ORDER BY start_date ASC
    """, (city,))

    rows = cursor.fetchall()
    conn.close()
    return rows


def get_events_by_date(date: str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    SELECT title, city, venue, data
    FROM events
    ORDER BY start_date ASC
    """)

    rows = [row for row in cursor.fetchall() if event_occurs_on_date(json.loads(row[3]), date)]
    conn.close()
    return [(row[0], row[1], row[2]) for row in rows]


# --------------------------------------------------
# Debug / CLI
# --------------------------------------------------
if __name__ == "__main__":
    init_db()

    print("Sample Events:")
    events = get_all_events(10)

    for e in events:
        print(e)
