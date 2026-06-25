from scraper.parsers import (
    classify_category,
    parse_date_range,
    parse_german_date,
    parse_opening_hours,
    parse_price,
    parse_time,
    parse_venue_location,
)


def test_classify_category_maps_known_genre():
    category, genre = classify_category("Jazz & Blues Abend")

    assert category == "CONCERT"
    assert genre == "Jazz & Blues Abend"


def test_parse_price_detects_paid_range():
    result = parse_price("VVK 12 EUR\nAbendkasse 15 EUR")

    assert result["price_type"] == "PAID"
    assert result["price_min"] == 12.0
    assert result["price_max"] == 15.0
    assert result["price_note"] == "VVK 12 EUR | Abendkasse 15 EUR"


def test_parse_price_detects_free_entry():
    result = parse_price("Eintritt frei")

    assert result["price_type"] == "FREE"
    assert result["price_min"] is None
    assert result["price_max"] is None


def test_parse_time_extracts_range_and_doors():
    result = parse_time("Einlass: 19:00 Uhr, 20.00 - 22.30 Uhr")

    assert result["time_doors"] == "19:00"
    assert result["time_start"] == "20:00"
    assert result["time_end"] == "22:30"


def test_parse_venue_location_splits_city():
    venue, city = parse_venue_location("Eventhalle Mitte - Remscheid")

    assert venue == "Eventhalle Mitte"
    assert city == "Remscheid"


def test_parse_german_date_and_range():
    assert parse_german_date("26. Februar 2026") == "2026-02-26"
    assert parse_date_range("vom 1. März bis 3. März 2026") == ("2026-03-01", "2026-03-03")


def test_parse_opening_hours_extracts_hours():
    result = parse_opening_hours("Mo-Fr 10-18 Uhr")

    assert result == {
        "@type": "OpeningHoursSpecification",
        "opens": "10:00",
        "closes": "18:00",
    }