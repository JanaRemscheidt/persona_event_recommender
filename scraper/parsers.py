"""
Parsing utilities for German dates, prices, times, and categories.
"""

import re
from typing import Optional

# Category mapping
CATEGORY_MAP = {
    "a capella": "CONCERT",
    "alternative": "CONCERT",
    "blasmusik": "CONCERT",
    "blues": "CONCERT",
    "soul": "CONCERT",
    "r&b": "CONCERT",
    "gospel": "CONCERT",
    "chormusik": "CONCERT",
    "electronic": "CONCERT",
    "festival": "CONCERT",
    "jam-session": "CONCERT",
    "jazz": "CONCERT",
    "klassik": "CONCERT",
    "neue musik": "CONCERT",
    "mitsingkonzert": "CONCERT",
    "orgelmusik": "CONCERT",
    "pop": "CONCERT",
    "rap": "CONCERT",
    "hip hop": "CONCERT",
    "reggae": "CONCERT",
    "ska": "CONCERT",
    "rock": "CONCERT",
    "schlager": "CONCERT",
    "oldies": "CONCERT",
    "singer": "CONCERT",
    "songwriter": "CONCERT",
    "weltmusik": "CONCERT",
    "kabarett": "SHOW",
    "comedy": "SHOW",
    "offene bühne": "SHOW",
    "poetry slam": "SHOW",
    "show": "SHOW",
    "zauber": "SHOW",
    "magie": "SHOW",
    "zirkus": "SHOW",
    "varieté": "SHOW",
    "schauspiel": "THEATER",
    "komödie": "THEATER",
    "figurentheater": "THEATER",
    "musical": "THEATER",
    "oper": "THEATER",
    "operette": "THEATER",
    "tanz": "DANCE",
    "tanztheater": "DANCE",
    "literatur": "READING",
    "lesung": "READING",
    "hörspiel": "READING",
    "party": "PARTY",
    "clubkultur": "PARTY",
    "märkte": "MARKETS",
    "messen": "MARKETS",
    "feste": "MARKETS",
    "stadtführungen": "GUIDED_TOUR",
    "erlebnisführungen": "GUIDED_TOUR",
    "sightseeing": "GUIDED_TOUR",
    "industriekultur": "GUIDED_TOUR",
    "food": "FOOD_DRINK",
    "drinks": "FOOD_DRINK",
    "dinnershows": "FOOD_DRINK",
    "natur": "NATURE",
    "gärten": "NATURE",
    "parks": "NATURE",
    "umwelt": "NATURE",
    "tierparks": "NATURE",
    "wanderungen": "NATURE",
    "radtouren": "NATURE",
    "schwimmen": "WELLNESS",
    "wellness": "WELLNESS",
    "sport": "SPORT",
    "kinderprogramm": "KIDS",
    "teens": "KIDS",
    "kultur für kinder & jugendliche": "KIDS",
    "karneval": "CARNIVAL",
    "advent": "CHRISTMAS",
    "weihnachtszeit": "CHRISTMAS",
    "religion": "RELIGION",
    "glaube": "RELIGION",
    "vortrag": "LECTURE",
    "infotainment": "LECTURE",
    "talk": "LECTURE",
    "workshop": "LECTURE",
    "online-veranstaltung": "DIGITAL",
    "bildung": "EDUCATION",
    "ausbildung": "EDUCATION",
    "ausstellung": "EXHIBITION",
    "performance": "EXHIBITION",
    "kunst": "EXHIBITION",
    "vorträge": "ART",
    "führungen": "ART",
    "museen": "MUSEUMS",
    "film": "FILM",
    "kino": "FILM",
}

GERMAN_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8,
    "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}


def classify_category(genre_text: str) -> tuple[str, Optional[str]]:
    """Map a genre label to our category enum + genre string."""
    if not genre_text:
        return "OTHER", None

    genre_lower = genre_text.lower().strip()
    for key, cat in CATEGORY_MAP.items():
        if key in genre_lower:
            return cat, genre_text.strip()

    return "OTHER", genre_text.strip()


def parse_price(text: str) -> dict:
    """Extract pricing info from German text."""
    result = {
        "price_type": None,
        "price_min": None,
        "price_max": None,
        "price_note": None,
    }

    if not text:
        return result

    lower = text.lower()

    if any(kw in lower for kw in ["eintritt frei", "kostenlos", "eintritt ist frei",
                                   "free entry", "freier eintritt"]):
        result["price_type"] = "FREE"
        return result

    if "spendenbasis" in lower or "hutsammlung" in lower:
        result["price_type"] = "DONATION"
        return result

    amounts = re.findall(r"(\d+[,.]?\d*)\s*(?:EUR|€|Euro)", text, re.IGNORECASE)
    if amounts:
        parsed = [float(a.replace(",", ".")) for a in amounts]
        result["price_type"] = "PAID"
        result["price_min"] = min(parsed)
        result["price_max"] = max(parsed)

        price_lines = []
        for line in text.split("\n"):
            if re.search(r"\d+[,.]?\d*\s*(?:EUR|€|Euro)", line, re.IGNORECASE):
                price_lines.append(line.strip())
        if price_lines:
            result["price_note"] = " | ".join(price_lines)

    return result


def parse_time(time_text: str) -> dict:
    """Parse time strings like '20:00 Uhr', '19.30 Uhr', 'Einlass: 19:00'."""
    result = {"time_start": None, "time_end": None, "time_doors": None}

    if not time_text:
        return result

    doors_match = re.search(r"(?:Einlass|Türöffnung)[:\s]*(\d{1,2})[.:](\d{2})", time_text)
    if doors_match:
        result["time_doors"] = f"{int(doors_match.group(1)):02d}:{doors_match.group(2)}"

    range_match = re.search(r"(\d{1,2})[.:](\d{2})\s*(?:–|-|bis)\s*(\d{1,2})[.:](\d{2})", time_text)
    if range_match:
        result["time_start"] = f"{int(range_match.group(1)):02d}:{range_match.group(2)}"
        result["time_end"] = f"{int(range_match.group(3)):02d}:{range_match.group(4)}"
        return result

    all_times = re.findall(r"(\d{1,2})[.:](\d{2})", time_text)
    if all_times:
        for h, m in all_times:
            t = f"{int(h):02d}:{m}"
            if t != result["time_doors"]:
                result["time_start"] = t
                break
        if not result["time_start"] and all_times:
            result["time_start"] = f"{int(all_times[0][0]):02d}:{all_times[0][1]}"

    return result


def parse_venue_location(text: str) -> tuple[Optional[str], Optional[str]]:
    """Split 'Venue Name – City' into (venue_name, city)."""
    if not text:
        return None, None
    text = text.strip()
    for sep in [" – ", " - ", " — "]:
        if sep in text:
            parts = text.split(sep, 1)
            return parts[0].strip(), parts[1].strip()
    return text, None


def parse_german_date(text: str, default_year: Optional[int] = None) -> Optional[str]:
    """Parse German dates like '26.02.2026', '26. Februar 2026' → 'YYYY-MM-DD'."""
    if not text:
        return None

    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if m:
        return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"

    m = re.search(r"(\d{1,2})\.\s*(\w+)\s+(\d{4})", text)
    if m:
        month = GERMAN_MONTHS.get(m.group(2).lower())
        if month:
            return f"{m.group(3)}-{month:02d}-{int(m.group(1)):02d}"

    m = re.search(r"(\d{1,2})\.\s*(\w+)", text)
    if m and default_year:
        month = GERMAN_MONTHS.get(m.group(2).lower())
        if month:
            return f"{default_year}-{month:02d}-{int(m.group(1)):02d}"

    return None


def parse_date_range(text: str) -> tuple[Optional[str], Optional[str]]:
    """Extract German date range from text → (start_date, end_date) in YYYY-MM-DD format."""
    if not text:
        return None, None

    patterns = [
        r"(\d{1,2}\.\d{1,2}\.\d{4})\s*[-–]\s*(\d{1,2}\.\d{1,2}\.\d{4})",
        r"vom\s+(\d{1,2}\.\s*\w+(?:\s*\d{4})?)\s*(?:bis|[-–])\s*(\d{1,2}\.\s*\w+\s*\d{4})",
        r"(\d{1,2}\.\s*\w+)\s*(?:bis|[-–])\s*(\d{1,2}\.\s*\w+)\s+(\d{4})",
        r"(\d{1,2}\.\s*\w+)\s*[-–]\s*(\d{1,2}\.\s*\w+)\s+(\d{4})",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            continue

        if len(match.groups()) == 2:
            start_raw, end_raw = match.group(1), match.group(2)
            end_year = None
            year_match = re.search(r"(\d{4})", end_raw)
            if year_match:
                end_year = int(year_match.group(1))
            start = parse_german_date(start_raw, default_year=end_year)
            end = parse_german_date(end_raw)
            if start and end:
                return start, end

        if len(match.groups()) == 3:
            start_raw, end_raw, year_raw = match.group(1), match.group(2), match.group(3)
            year = int(year_raw)
            start = parse_german_date(start_raw, default_year=year)
            end = parse_german_date(f"{end_raw} {year}")
            if start and end:
                return start, end

    return None, None


def parse_opening_hours(text: str) -> Optional[dict]:
    """Extract opening hours from description text."""
    match = re.search(
        r"(Mo|Di|Mi|Do|Fr|Sa|So)[–-](Mo|Di|Mi|Do|Fr|Sa|So).*?(\d{1,2})\s*[–-]\s*(\d{1,2})",
        text
    )
    if match:
        return {
            "@type": "OpeningHoursSpecification",
            "opens": f"{int(match.group(3)):02d}:00",
            "closes": f"{int(match.group(4)):02d}:00",
        }
    return None
