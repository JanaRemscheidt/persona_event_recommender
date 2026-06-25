"""
Schema.org JSON-LD converter for events.
"""

from datetime import datetime
from typing import Optional
from scraper.models import Event
from scraper.parsers import parse_opening_hours

BASE_URL = "https://www.remscheid-live.de"

# Type mapping from categories to schema.org types
TYPE_MAP = {
    "CONCERT": "MusicEvent",
    "SHOW": "TheaterEvent",
    "THEATER": "TheaterEvent",
    "DANCE": "DanceEvent",
    "READING": "LiteraryEvent",
    "PARTY": "SocialEvent",
    "MARKETS": "Event",
    "GUIDED_TOUR": "Event",
    "FOOD_DRINK": "FoodEvent",
    "NATURE": "Event",
    "WELLNESS": "Event",
    "SPORT": "SportsEvent",
    "KIDS": "ChildrensEvent",
    "CARNIVAL": "Event",
    "CHRISTMAS": "Event",
    "RELIGION": "SocialEvent",
    "LECTURE": "EducationEvent",
    "DIGITAL": "EducationEvent",
    "EDUCATION": "EducationEvent",
    "EXHIBITION": "ExhibitionEvent",
    "ART": "VisualArtsEvent",
    "MUSEUMS": "Event",
    "FILM": "ScreeningEvent",
}


def event_to_schema_org(event: Event) -> dict:
    """Convert Event object to schema.org JSON-LD format."""
    schema_event = {
        "@context": "https://schema.org",
        "@type": TYPE_MAP.get(event.category, "Event"),
        "@id": f"{BASE_URL}/event/{event.id}",
        "name": event.title,
        "description": event.description,
        "url": event.url,
    }

    # Date handling
    start_date, end_date = _build_datetime_fields(event)
    if start_date:
        schema_event["startDate"] = start_date
    if end_date:
        schema_event["endDate"] = end_date

    # Duration (if we can calculate it)
    if start_date and end_date and "T" in start_date and "T" in end_date:
        duration = _calculate_duration(start_date, end_date)
        if duration:
            schema_event["duration"] = duration

    # Door time
    if event.time_info.time_doors and event.date_info.date:
        schema_event["doorTime"] = f"{event.date_info.date}T{event.time_info.time_doors}:00"

    # Location
    if event.venue_info.venue_name or event.venue_info.venue_city or event.venue_info.venue_address:
        schema_event["location"] = _build_location(event.venue_info)

    # Performer/Artist
    if event.subtitle:
        schema_event["performer"] = {
            "@type": "Organization",
            "name": event.subtitle,
        }

    # Images
    if event.image_urls:
        schema_event["image"] = event.image_urls

    # Offers (pricing)
    if event.pricing.price_type or event.pricing.price_min is not None or event.is_soldout:
        schema_event["offers"] = _build_offers(event)

    # Keywords
    keywords = []
    if event.genre:
        keywords.append(event.genre)
    if event.category:
        keywords.append(event.category)
    if keywords:
        schema_event["keywords"] = keywords

    # Event status
    schema_event["eventStatus"] = (
        "https://schema.org/EventCancelled"
        if event.is_soldout
        else "https://schema.org/EventScheduled"
    )

    # Attendance mode
    if event.category == "DIGITAL":
        schema_event["eventAttendanceMode"] = "https://schema.org/OnlineEventAttendanceMode"
    else:
        schema_event["eventAttendanceMode"] = "https://schema.org/OfflineEventAttendanceMode"

    # Opening hours (if applicable)
    if event.description:
        hours = parse_opening_hours(event.description)
        if hours:
            schema_event["openingHoursSpecification"] = hours

    # Remove None values
    schema_event = {k: v for k, v in schema_event.items() if v is not None}

    return schema_event


def _build_datetime_fields(event: Event) -> tuple[Optional[str], Optional[str]]:
    """Build ISO datetime strings for startDate and endDate."""
    start_date = None
    end_date = None

    # Multi-day events (exhibitions, etc.)
    if event.date_info.date_start:
        if event.time_info.time_start:
            start_date = f"{event.date_info.date_start}T{event.time_info.time_start}:00"
        else:
            start_date = event.date_info.date_start

        if event.time_info.time_end:
            end_date = f"{event.date_info.date_start}T{event.time_info.time_end}:00"
        elif event.date_info.date_end:
            end_date = event.date_info.date_end

    # Single day events (concerts, theater, etc.)
    elif event.date_info.date:
        if event.time_info.time_start:
            start_date = f"{event.date_info.date}T{event.time_info.time_start}:00"
        else:
            start_date = event.date_info.date

        if event.time_info.time_end:
            end_date = f"{event.date_info.date}T{event.time_info.time_end}:00"

    # Explicit end date override
    if event.date_info.date_end and not end_date:
        end_date = event.date_info.date_end

    return start_date, end_date


def _build_location(venue_info) -> dict:
    """Build schema.org Place object."""
    location = {
        "@type": "Place",
        "name": venue_info.venue_name,
    }

    if venue_info.venue_address or venue_info.venue_city:
        location["address"] = {
            "@type": "PostalAddress",
            "addressLocality": venue_info.venue_city,
            "streetAddress": venue_info.venue_address,
            "addressCountry": "DE",
        }

    # Remove None values from address
    if "address" in location:
        location["address"] = {k: v for k, v in location["address"].items() if v is not None}

    return {k: v for k, v in location.items() if v is not None}


def _build_offers(event: Event) -> dict:
    """Build schema.org Offer object."""
    availability = "SoldOut" if event.is_soldout else "InStock"

    offer = {
        "@type": "Offer",
        "availability": f"https://schema.org/{availability}",
        "url": event.url,
        "validFrom": event.scraped_at,
    }

    # Price
    if event.pricing.price_min is not None:
        offer["price"] = str(event.pricing.price_min)
        offer["priceCurrency"] = "EUR"
    elif event.pricing.price_type == "FREE":
        offer["price"] = 0
        offer["priceCurrency"] = "EUR"
    elif event.pricing.price_type == "DONATION":
        offer["price"] = 0
        offer["priceCurrency"] = "EUR"
        offer["description"] = "Donation"

    if event.pricing.price_note:
        offer["description"] = event.pricing.price_note

    return {k: v for k, v in offer.items() if v is not None}


def _calculate_duration(start_date: str, end_date: str) -> Optional[str]:
    """Calculate ISO 8601 duration from two ISO datetime strings."""
    try:
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
        if end_dt <= start_dt:
            return None
        
        delta = end_dt - start_dt
        hours = delta.seconds // 3600
        minutes = (delta.seconds % 3600) // 60

        duration = "PT"
        if hours:
            duration += f"{hours}H"
        if minutes:
            duration += f"{minutes}M"

        return duration if duration != "PT" else None
    except Exception:
        return None
