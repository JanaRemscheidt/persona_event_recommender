from scraper.models import DateInfo, Event, Pricing, TimeInfo, VenueInfo
from scraper.schema_converter import event_to_schema_org


def test_event_to_schema_org_builds_expected_payload():
    event = Event(
        id="concert-1",
        title="Night Session",
        subtitle="The Blue Band",
        description="Mo-Fr 10-18 Uhr",
        category="CONCERT",
        genre="Jazz",
        date_info=DateInfo(date="2026-04-19"),
        time_info=TimeInfo(time_start="20:00", time_end="22:00", time_doors="19:00"),
        venue_info=VenueInfo(venue_name="Kulturbahnhof", venue_city="Remscheid", venue_address="Bahnhofstr. 1"),
        pricing=Pricing(price_type="PAID", price_min=12.0, price_max=15.0, price_note="VVK 12 EUR | AK 15 EUR"),
        image_urls=["https://example.com/image.jpg"],
        url="https://example.com/event/concert-1",
        scraped_at="2026-04-19T12:00:00+00:00",
    )

    schema_event = event_to_schema_org(event)

    assert schema_event["@context"] == "https://schema.org"
    assert schema_event["@type"] == "MusicEvent"
    assert schema_event["@id"].endswith("/event/concert-1")
    assert schema_event["startDate"] == "2026-04-19T20:00:00"
    assert schema_event["endDate"] == "2026-04-19T22:00:00"
    assert schema_event["doorTime"] == "2026-04-19T19:00:00"
    assert schema_event["location"]["name"] == "Kulturbahnhof"
    assert schema_event["offers"]["price"] == "12.0"
    assert schema_event["keywords"] == ["Jazz", "CONCERT"]
    assert schema_event["eventAttendanceMode"] == "https://schema.org/OfflineEventAttendanceMode"