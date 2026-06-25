"""
Event data model and type definitions.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Pricing:
    """Represents event pricing information."""
    price_type: Optional[str] = None  # FREE, PAID, DONATION
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    price_note: Optional[str] = None


@dataclass
class TimeInfo:
    """Represents event timing information."""
    time_start: Optional[str] = None  # HH:MM
    time_end: Optional[str] = None    # HH:MM
    time_doors: Optional[str] = None  # HH:MM


@dataclass
class VenueInfo:
    """Represents venue/location information."""
    venue_name: Optional[str] = None
    venue_city: Optional[str] = None
    venue_address: Optional[str] = None


@dataclass
class DateInfo:
    """Represents date information for events."""
    date: Optional[str] = None          # Primary date (YYYY-MM-DD)
    date_start: Optional[str] = None    # Start date for multi-day events (YYYY-MM-DD)
    date_end: Optional[str] = None      # End date for multi-day events (YYYY-MM-DD)
    raw_date_string: Optional[str] = None


@dataclass
class Event:
    """Represents a cultural event."""
    id: str
    title: Optional[str] = None
    subtitle: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None  # CONCERT, THEATER, EXHIBITION, etc.
    genre: Optional[str] = None
    
    date_info: DateInfo = field(default_factory=DateInfo)
    time_info: TimeInfo = field(default_factory=TimeInfo)
    venue_info: VenueInfo = field(default_factory=VenueInfo)
    pricing: Pricing = field(default_factory=Pricing)
    
    image_urls: list[str] = field(default_factory=list)
    url: Optional[str] = None
    ical_url: Optional[str] = None
    is_soldout: bool = False
    scraped_at: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert event to dictionary (flat structure for JSON compatibility)."""
        return {
            "id": self.id,
            "title": self.title,
            "subtitle": self.subtitle,
            "description": self.description,
            "category": self.category,
            "genre": self.genre,
            "date": self.date_info.date,
            "date_start": self.date_info.date_start,
            "date_end": self.date_info.date_end,
            "raw_date_string": self.date_info.raw_date_string,
            "time_start": self.time_info.time_start,
            "time_end": self.time_info.time_end,
            "time_doors": self.time_info.time_doors,
            "venue_name": self.venue_info.venue_name,
            "venue_city": self.venue_info.venue_city,
            "venue_address": self.venue_info.venue_address,
            "price_type": self.pricing.price_type,
            "price_min": self.pricing.price_min,
            "price_max": self.pricing.price_max,
            "price_note": self.pricing.price_note,
            "image_urls": self.image_urls,
            "url": self.url,
            "ical_url": self.ical_url,
            "is_soldout": self.is_soldout,
            "scraped_at": self.scraped_at,
        }

    @staticmethod
    def from_dict(data: dict) -> "Event":
        """Create Event from flat dictionary structure."""
        return Event(
            id=data.get("id"),
            title=data.get("title"),
            subtitle=data.get("subtitle"),
            description=data.get("description"),
            category=data.get("category"),
            genre=data.get("genre"),
            date_info=DateInfo(
                date=data.get("date"),
                date_start=data.get("date_start"),
                date_end=data.get("date_end"),
                raw_date_string=data.get("raw_date_string"),
            ),
            time_info=TimeInfo(
                time_start=data.get("time_start"),
                time_end=data.get("time_end"),
                time_doors=data.get("time_doors"),
            ),
            venue_info=VenueInfo(
                venue_name=data.get("venue_name"),
                venue_city=data.get("venue_city"),
                venue_address=data.get("venue_address"),
            ),
            pricing=Pricing(
                price_type=data.get("price_type"),
                price_min=data.get("price_min"),
                price_max=data.get("price_max"),
                price_note=data.get("price_note"),
            ),
            image_urls=data.get("image_urls", []),
            url=data.get("url"),
            ical_url=data.get("ical_url"),
            is_soldout=data.get("is_soldout", False),
            scraped_at=data.get("scraped_at"),
        )
