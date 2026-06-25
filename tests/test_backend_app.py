import math
import json
import sqlite3

import backend.app as backend_app
from utils.matching import (
    DEFAULT_GROUP_WEIGHTS,
    apply_group_weights,
    compute_weighted_cosine_similarity,
    flatten_features,
)


def _create_event_db(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE events (
            id TEXT PRIMARY KEY,
            title TEXT,
            start_date TEXT,
            end_date TEXT,
            city TEXT,
            venue TEXT,
            category TEXT,
            schema_type TEXT,
            url TEXT,
            opening_hours TEXT,
            data TEXT
        )
        """
    )

    event_one = {
        "@context": "https://schema.org",
        "@type": "MusicEvent",
        "@id": "https://example.com/event/1",
        "name": "Jazz Night",
        "description": "Live jazz",
        "url": "https://example.com/event/1",
        "startDate": "2026-04-19T20:00:00",
        "endDate": "2026-04-19T22:00:00",
        "location": {
            "@type": "Place",
            "name": "Kulturbahnhof",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Remscheid",
                "streetAddress": "Bahnhofstr. 1",
                "addressCountry": "DE",
            },
        },
        "image": ["https://example.com/image-1.jpg"],
        "offers": {"@type": "Offer", "price": "12.0", "priceCurrency": "EUR"},
    }

    event_two = {
        "@context": "https://schema.org",
        "@type": "TheaterEvent",
        "@id": "https://example.com/event/2",
        "name": "Stage Play",
        "description": "A theater evening",
        "url": "https://example.com/event/2",
        "startDate": "2026-04-20",
        "location": {
            "@type": "Place",
            "name": "Stadttheater",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Wuppertal",
                "streetAddress": "Theaterplatz 1",
                "addressCountry": "DE",
            },
        },
    }

    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/1",
            event_one["name"],
            event_one["startDate"],
            event_one["endDate"],
            "Remscheid",
            "Kulturbahnhof",
            None,
            event_one["@type"],
            event_one["url"],
            None,
            json.dumps(event_one, ensure_ascii=False),
        ),
    )
    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/2",
            event_two["name"],
            event_two["startDate"],
            None,
            "Wuppertal",
            "Stadttheater",
            None,
            event_two["@type"],
            event_two["url"],
            None,
            json.dumps(event_two, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()
def test_api_returns_events_and_applies_filters(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)
    personas_path.write_text(
        json.dumps([
            {"name": "Kulturfan", "description": "Mag Musik"},
            {"name": "Familie", "description": "Sucht Kinderangebote"},
        ], ensure_ascii=False),
        encoding="utf-8",
    )

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    response = client.get("/api/events?limit=1")
    payload = response.get_json()
    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["count"] == 1
    assert payload["events"][0]["title"] == "Jazz Night"
    assert payload["events"][0]["venue_city"] == "Remscheid"

    filtered = client.get("/api/events?city=Wuppertal")
    filtered_payload = filtered.get_json()
    assert filtered.status_code == 200
    assert filtered_payload["count"] == 1
    assert filtered_payload["events"][0]["title"] == "Stage Play"

    searched = client.get("/api/events?search=Jazz")
    searched_payload = searched.get_json()
    assert searched.status_code == 200
    assert searched_payload["count"] == 1
    assert searched_payload["events"][0]["title"] == "Jazz Night"


def test_convert_schema_to_frontend_replaces_past_single_day_dates(monkeypatch):
    from datetime import date as real_date

    class _FixedDate:
        @staticmethod
        def today():
            return real_date(2026, 5, 21)

    monkeypatch.setattr(backend_app, "date", _FixedDate)

    frontend_event = backend_app.convert_schema_to_frontend({
        "@context": "https://schema.org",
        "@type": "Event",
        "@id": "https://example.com/event/past-date",
        "name": "Past Date Event",
        "description": "Has a past start date only",
        "url": "https://example.com/event/past-date",
        "startDate": "2026-05-10",
    })

    assert frontend_event["date"] == "2026-05-21"
    assert frontend_event["end_date"] == ""


def test_convert_schema_to_frontend_strips_leading_info_prefix():
    frontend_event = backend_app.convert_schema_to_frontend({
        "@context": "https://schema.org",
        "@type": "Event",
        "@id": "https://example.com/event/info-prefix",
        "name": "Info Event",
        "description": "Info: Das ist die Beschreibung.",
        "url": "https://example.com/event/info-prefix",
        "startDate": "2026-05-10",
    })

    assert frontend_event["description"] == "Das ist die Beschreibung."
    assert frontend_event["subtitle"] == "Das ist die Beschreibung."


def test_convert_schema_to_frontend_keeps_inner_info_text():
    frontend_event = backend_app.convert_schema_to_frontend({
        "@context": "https://schema.org",
        "@type": "Event",
        "@id": "https://example.com/event/info-inner",
        "name": "Info Inner Event",
        "description": "Das Wort Info bleibt im Text erhalten.",
        "url": "https://example.com/event/info-inner",
        "startDate": "2026-05-10",
    })

    assert frontend_event["description"] == "Das Wort Info bleibt im Text erhalten."
    assert frontend_event["subtitle"] == "Das Wort Info bleibt im Text erhalten."


def test_api_returns_cities_stats_and_personas(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)
    personas_path.write_text(json.dumps([{"name": "Kulturfan"}], ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    cities = client.get("/api/cities").get_json()
    assert cities["success"] is True
    assert cities["cities"] == ["Remscheid", "Wuppertal"]

    stats = client.get("/api/stats").get_json()
    assert stats["success"] is True
    assert stats["total_events"] == 2
    assert stats["cities"] == 2
    assert stats["categories"] == 0

    personas = client.get("/api/personas").get_json()
    assert personas["success"] is True
    assert personas["count"] == 1
    assert personas["personas"][0]["name"] == "Kulturfan"
def test_weighted_cosine_similarity_prefers_matching_event():
    persona = {
        "dimensions": {
            "audience": {
                "families": 0.0,
                "teenagers": 0.0,
                "young_adults": 0.6,
                "seniors": 0.0,
                "students": 1.0,
                "tourists": 0.0,
                "couples": 0.0,
                "singles": 0.0,
                "friends": 0.0,
                "locals": 0.4,
                "adults": 0.4,
            },
            "style": {
                "classic": 0.0,
                "contemporary": 0.0,
                "alternative": 1.0,
                "mainstream": 0.0,
                "minimalist": 0.0,
                "luxurious": 0.0,
            },
            "emotion": {
                "joyful": 0.0,
                "humorous": 0.0,
                "romantic": 0.0,
                "dramatic": 0.0,
                "melancholic": 0.5,
                "exciting": 0.5,
                "relaxing": 0.6,
            },
            "environment": {
                "urban": 1.0,
                "nature": 0.0,
                "indoor": 0.0,
                "outdoor": 0.0,
                "historic": 0.0,
                "industrial": 0.0,
            },
            "vibes": {
                "instagrammable": 0.0,
                "spiritual": 0.0,
                "retro": 0.0,
                "futuristic": 0.0,
                "edgy": 1.0,
                "bohemian": 0.0,
                "surreal": 1.0,
                "elegant": 0.0,
                "mystical": 0.0,
                "playful": 0.0,
                "dark": 0.0,
                "raw": 0.0,
                "cozy": 0.0,
            },
            "activity": 0.2,
            "social_distance": 0.8,
            "participation": 0.2,
        }
    }

    matching_event = {
        "ai_features": {
            "dimensions": {
                "audience": {
                    "families": 0.0,
                    "teenagers": 0.0,
                    "young_adults": 0.8,
                    "seniors": 0.0,
                    "students": 1.0,
                    "tourists": 0.0,
                    "couples": 0.0,
                    "singles": 0.0,
                    "friends": 0.2,
                    "locals": 0.7,
                    "adults": 0.5,
                },
                "style": {
                    "classic": 0.0,
                    "contemporary": 0.2,
                    "alternative": 1.0,
                    "mainstream": 0.0,
                    "minimalist": 0.0,
                    "luxurious": 0.0,
                },
                "emotion": {
                    "joyful": 0.0,
                    "humorous": 0.0,
                    "romantic": 0.0,
                    "dramatic": 0.0,
                    "melancholic": 0.4,
                    "exciting": 0.8,
                    "relaxing": 0.5,
                },
                "environment": {
                    "urban": 1.0,
                    "nature": 0.0,
                    "indoor": 0.4,
                    "outdoor": 0.0,
                    "historic": 0.0,
                    "industrial": 0.0,
                },
                "vibes": {
                    "instagrammable": 0.0,
                    "spiritual": 0.0,
                    "retro": 0.0,
                    "futuristic": 0.0,
                    "edgy": 1.0,
                    "bohemian": 0.0,
                    "surreal": 1.0,
                    "elegant": 0.0,
                    "mystical": 0.0,
                    "playful": 0.0,
                    "dark": 0.0,
                    "raw": 0.0,
                    "cozy": 0.1,
                },
                "activity": 0.3,
                "social_distance": 0.7,
                "participation": 0.2,
            }
        }
    }

    mismatch_event = {
        "ai_features": {
            "dimensions": {
                "audience": {
                    "families": 1.0,
                    "teenagers": 0.0,
                    "young_adults": 0.0,
                    "seniors": 1.0,
                    "students": 0.0,
                    "tourists": 0.0,
                    "couples": 0.8,
                    "singles": 0.0,
                    "friends": 0.0,
                    "locals": 0.0,
                    "adults": 0.0,
                },
                "style": {
                    "classic": 1.0,
                    "contemporary": 0.0,
                    "alternative": 0.0,
                    "mainstream": 1.0,
                    "minimalist": 0.0,
                    "luxurious": 0.0,
                },
                "emotion": {
                    "joyful": 0.9,
                    "humorous": 1.0,
                    "romantic": 0.0,
                    "dramatic": 0.0,
                    "melancholic": 0.0,
                    "exciting": 0.0,
                    "relaxing": 0.1,
                },
                "environment": {
                    "urban": 0.0,
                    "nature": 0.0,
                    "indoor": 1.0,
                    "outdoor": 0.0,
                    "historic": 0.0,
                    "industrial": 0.0,
                },
                "vibes": {
                    "instagrammable": 0.0,
                    "spiritual": 0.0,
                    "retro": 1.0,
                    "futuristic": 0.0,
                    "edgy": 0.0,
                    "bohemian": 0.0,
                    "surreal": 0.0,
                    "elegant": 0.0,
                    "mystical": 0.0,
                    "playful": 1.0,
                    "dark": 0.0,
                    "raw": 0.0,
                    "cozy": 1.0,
                },
                "activity": 0.0,
                "social_distance": 0.2,
                "participation": 0.0,
            }
        }
    }

    matching_score = compute_weighted_cosine_similarity(persona, matching_event, DEFAULT_GROUP_WEIGHTS)
    mismatch_score = compute_weighted_cosine_similarity(persona, mismatch_event, DEFAULT_GROUP_WEIGHTS)

    assert matching_score["vector_length"] == mismatch_score["vector_length"]
    assert matching_score["score"] > mismatch_score["score"]


def test_similarity_score_to_display_maps_to_curve():
    assert backend_app.similarity_score_to_display(0.0) == 0.0
    assert backend_app.similarity_score_to_display(1.0) == 10.0
    assert backend_app.similarity_score_to_display(0.5) == 2.5
    assert backend_app.similarity_score_to_display(-1.0) == 0.0
    assert backend_app.similarity_score_to_display(2.0) == 10.0


def test_group_weights_are_distributed_across_dimensions():
    source = {
        "audience": {feature_name: 1.0 for feature_name in [
            "families",
            "teenagers",
            "young_adults",
            "seniors",
            "students",
            "tourists",
            "couples",
            "singles",
            "friends",
            "locals",
            "adults",
        ]},
        "emotion": {feature_name: 1.0 for feature_name in [
            "joyful",
            "humorous",
            "romantic",
            "dramatic",
            "melancholic",
            "exciting",
            "relaxing",
        ]},
        "activity": 1.0,
        "social_distance": 1.0,
        "participation": 1.0,
    }

    flattened = flatten_features(source)
    weighted = apply_group_weights(flattened, DEFAULT_GROUP_WEIGHTS)

    group_weights = {}
    for group_name, value in zip(weighted["groups"], weighted["vector"]):
        group_weights.setdefault(group_name, 0.0)
        group_weights[group_name] += value

    assert math.isclose(group_weights["audience"], DEFAULT_GROUP_WEIGHTS["audience"], rel_tol=1e-9)
    assert math.isclose(group_weights["emotion"], DEFAULT_GROUP_WEIGHTS["emotion"], rel_tol=1e-9)
    assert math.isclose(group_weights["activity"], DEFAULT_GROUP_WEIGHTS["activity"], rel_tol=1e-9)
    assert math.isclose(group_weights["social_distance"], DEFAULT_GROUP_WEIGHTS["social_distance"], rel_tol=1e-9)
    assert math.isclose(group_weights["participation"], DEFAULT_GROUP_WEIGHTS["participation"], rel_tol=1e-9)


def test_api_returns_ranked_recommendations(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    jazz_event = {
        "@context": "https://schema.org",
        "@type": "MusicEvent",
        "@id": "https://example.com/event/1",
        "name": "Jazz Night",
        "description": "Live jazz",
        "url": "https://example.com/event/1",
        "startDate": "2026-04-19T20:00:00",
        "endDate": "2026-04-19T22:00:00",
        "location": {
            "@type": "Place",
            "name": "Kulturbahnhof",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Remscheid",
                "streetAddress": "Bahnhofstr. 1",
                "addressCountry": "DE",
            },
        },
        "image": ["https://example.com/image-1.jpg"],
        "offers": {"@type": "Offer", "price": "12.0", "priceCurrency": "EUR"},
        "ai_features": {
            "dimensions": {
                "audience": {
                    "families": 0.0,
                    "teenagers": 0.0,
                    "young_adults": 0.8,
                    "seniors": 0.0,
                    "students": 1.0,
                    "tourists": 0.0,
                    "couples": 0.0,
                    "singles": 0.0,
                    "friends": 0.2,
                    "locals": 0.7,
                    "adults": 0.5,
                },
                "style": {
                    "classic": 0.0,
                    "contemporary": 0.2,
                    "alternative": 1.0,
                    "mainstream": 0.0,
                    "minimalist": 0.0,
                    "luxurious": 0.0,
                },
                "emotion": {
                    "joyful": 0.0,
                    "humorous": 0.0,
                    "romantic": 0.0,
                    "dramatic": 0.0,
                    "melancholic": 0.4,
                    "exciting": 0.8,
                    "relaxing": 0.5,
                },
                "environment": {
                    "urban": 1.0,
                    "nature": 0.0,
                    "indoor": 0.4,
                    "outdoor": 0.0,
                    "historic": 0.0,
                    "industrial": 0.0,
                },
                "vibes": {
                    "instagrammable": 0.0,
                    "spiritual": 0.0,
                    "retro": 0.0,
                    "futuristic": 0.0,
                    "edgy": 1.0,
                    "bohemian": 0.0,
                    "surreal": 1.0,
                    "elegant": 0.0,
                    "mystical": 0.0,
                    "playful": 0.0,
                    "dark": 0.0,
                    "raw": 0.0,
                    "cozy": 0.1,
                },
                "activity": 0.3,
                "social_distance": 0.7,
                "participation": 0.2,
            }
        }
    }

    play_event = {
        "@context": "https://schema.org",
        "@type": "TheaterEvent",
        "@id": "https://example.com/event/2",
        "name": "Stage Play",
        "description": "A theater evening",
        "url": "https://example.com/event/2",
        "startDate": "2026-04-20",
        "location": {
            "@type": "Place",
            "name": "Stadttheater",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Wuppertal",
                "streetAddress": "Theaterplatz 1",
                "addressCountry": "DE",
            },
        },
        "ai_features": {
            "dimensions": {
                "audience": {
                    "families": 1.0,
                    "teenagers": 0.0,
                    "young_adults": 0.0,
                    "seniors": 1.0,
                    "students": 0.0,
                    "tourists": 0.0,
                    "couples": 0.8,
                    "singles": 0.0,
                    "friends": 0.0,
                    "locals": 0.0,
                    "adults": 0.0,
                },
                "style": {
                    "classic": 1.0,
                    "contemporary": 0.0,
                    "alternative": 0.0,
                    "mainstream": 1.0,
                    "minimalist": 0.0,
                    "luxurious": 0.0,
                },
                "emotion": {
                    "joyful": 0.9,
                    "humorous": 1.0,
                    "romantic": 0.0,
                    "dramatic": 0.0,
                    "melancholic": 0.0,
                    "exciting": 0.0,
                    "relaxing": 0.1,
                },
                "environment": {
                    "urban": 0.0,
                    "nature": 0.0,
                    "indoor": 1.0,
                    "outdoor": 0.0,
                    "historic": 0.0,
                    "industrial": 0.0,
                },
                "vibes": {
                    "instagrammable": 0.0,
                    "spiritual": 0.0,
                    "retro": 1.0,
                    "futuristic": 0.0,
                    "edgy": 0.0,
                    "bohemian": 0.0,
                    "surreal": 0.0,
                    "elegant": 0.0,
                    "mystical": 0.0,
                    "playful": 1.0,
                    "dark": 0.0,
                    "raw": 0.0,
                    "cozy": 1.0,
                },
                "activity": 0.0,
                "social_distance": 0.2,
                "participation": 0.0,
            }
        }
    }

    cursor.execute(
        "UPDATE events SET data = ? WHERE id = ?",
        (json.dumps(jazz_event, ensure_ascii=False), "schema:https://example.com/event/1"),
    )
    cursor.execute(
        "UPDATE events SET data = ? WHERE id = ?",
        (json.dumps(play_event, ensure_ascii=False), "schema:https://example.com/event/2"),
    )
    conn.commit()
    conn.close()

    personas_path.write_text(
        json.dumps([
            {
                "id": "persona_01",
                "name": "Leonie Hartmann",
                "dimensions": {
                    "audience": {
                        "families": 0.0,
                        "teenagers": 0.0,
                        "young_adults": 0.6,
                        "seniors": 0.0,
                        "students": 1.0,
                        "tourists": 0.0,
                        "couples": 0.0,
                        "singles": 0.0,
                        "friends": 0.0,
                        "locals": 0.4,
                        "adults": 0.4,
                    },
                    "style": {
                        "classic": 0.0,
                        "contemporary": 0.0,
                        "alternative": 1.0,
                        "mainstream": 0.0,
                        "minimalist": 0.0,
                        "luxurious": 0.0,
                    },
                    "emotion": {
                        "joyful": 0.0,
                        "humorous": 0.0,
                        "romantic": 0.0,
                        "dramatic": 0.0,
                        "melancholic": 0.5,
                        "exciting": 0.5,
                        "relaxing": 0.6,
                    },
                    "environment": {
                        "urban": 1.0,
                        "nature": 0.0,
                        "indoor": 0.0,
                        "outdoor": 0.0,
                        "historic": 0.0,
                        "industrial": 0.0,
                    },
                    "vibes": {
                        "instagrammable": 0.0,
                        "spiritual": 0.0,
                        "retro": 0.0,
                        "futuristic": 0.0,
                        "edgy": 1.0,
                        "bohemian": 0.0,
                        "surreal": 1.0,
                        "elegant": 0.0,
                        "mystical": 0.0,
                        "playful": 0.0,
                        "dark": 0.0,
                        "raw": 0.0,
                        "cozy": 0.0,
                    },
                    "activity": 0.2,
                    "social_distance": 0.8,
                    "participation": 0.2,
                },
            }
        ], ensure_ascii=False),
        encoding="utf-8",
    )

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    response = client.get("/api/recommendations?persona_id=persona_01&limit=2")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["count"] == 2
    assert payload["events"][0]["title"] == "Jazz Night"


def test_api_events_matches_opening_hours_description_on_weekday(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events")

    opening_hours_event = {
        "@context": "https://schema.org",
        "@type": "Event",
        "@id": "https://example.com/event/opening-hours",
        "name": "Museum Industriekultur Wuppertal · Museum für Frühindustiralisierung · Engels-Haus",
        "description": "Infos\n\nÖffnungszeiten\n\nDi-Fr: 9-17 Uhr\n\nSa/So/Feiertag: 10-18 Uhr\n\nJeden Sonntag 11:00 Uhr",
        "url": "https://example.com/event/opening-hours",
        "startDate": "2026-05-18",
        "location": {
            "@type": "Place",
            "name": "Engels-Haus",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Wuppertal",
                "streetAddress": "Engelsstraße 10",
                "addressCountry": "DE",
            },
        },
    }

    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/opening-hours",
            opening_hours_event["name"],
            opening_hours_event["startDate"],
            None,
            "Wuppertal",
            "Engels-Haus",
            None,
            opening_hours_event["@type"],
            opening_hours_event["url"],
            None,
            json.dumps(opening_hours_event, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()

    personas_path.write_text(json.dumps([{"name": "Kulturfan"}], ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    response = client.get("/api/events?date=2026-07-01")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["count"] == 1
    assert payload["events"][0]["title"] == opening_hours_event["name"]


def test_api_events_does_not_match_opening_hours_description_after_end_date(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events")

    closing_event = {
        "@context": "https://schema.org",
        "@type": "ExhibitionEvent",
        "@id": "https://example.com/event/closing-exhibition",
        "name": "Closing Exhibition",
        "description": "Infos\n\nÖffnungszeiten\n\nDi-Fr: 9-17 Uhr\n\nSa/So/Feiertag: 10-18 Uhr",
        "url": "https://example.com/event/closing-exhibition",
        "startDate": "2026-05-18T10:00:00",
        "endDate": "2026-10-11",
        "location": {
            "@type": "Place",
            "name": "Museum Example",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Wuppertal",
                "streetAddress": "Beispielstraße 1",
                "addressCountry": "DE",
            },
        },
    }

    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/closing-exhibition",
            closing_event["name"],
            closing_event["startDate"],
            closing_event["endDate"],
            "Wuppertal",
            "Museum Example",
            None,
            closing_event["@type"],
            closing_event["url"],
            None,
            json.dumps(closing_event, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()

    personas_path.write_text(json.dumps([{"name": "Kulturfan"}], ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    response = client.get("/api/events?date=2026-12-12")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["count"] == 0


def test_api_filters_events_by_date_using_occurrences(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    recurring_event = {
        "@context": "https://schema.org",
        "@type": "Event",
        "@id": "https://example.com/event/market",
        "name": "Wednesday Market",
        "description": "Weekly market",
        "url": "https://example.com/event/market",
        "startDate": "2026-06-03",
        "location": {
            "@type": "Place",
            "name": "Marktplatz",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Remscheid",
                "streetAddress": "Markt 1",
                "addressCountry": "DE",
            },
        },
        "occurrences": [
            {"startDate": "2026-06-03"},
            {"startDate": "2026-06-10"},
        ],
    }

    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/market",
            recurring_event["name"],
            recurring_event["startDate"],
            None,
            "Remscheid",
            "Marktplatz",
            None,
            recurring_event["@type"],
            recurring_event["url"],
            None,
            json.dumps(recurring_event, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()

    personas_path.write_text(json.dumps([{"name": "Kulturfan"}], ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    response = client.get("/api/events?date=2026-06-10")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["count"] == 1
    assert payload["events"][0]["title"] == "Wednesday Market"


def test_api_recommendations_deduplicate_event_series(tmp_path, monkeypatch):
    db_path = tmp_path / "events.db"
    personas_path = tmp_path / "personas.json"

    _create_event_db(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM events")

    duplicate_one = {
        "@context": "https://schema.org",
        "@type": "ExhibitionEvent",
        "@id": "https://example.com/event/exhibition-a",
        "name": "Summer Exhibition",
        "description": "A long-running exhibition",
        "url": "https://example.com/event/exhibition-a",
        "startDate": "2026-07-01",
        "endDate": "2026-07-15",
        "location": {
            "@type": "Place",
            "name": "Kunsthalle",
            "address": {
                "@type": "PostalAddress",
                "addressLocality": "Remscheid",
                "streetAddress": "Museumstr. 1",
                "addressCountry": "DE",
            },
        },
    }

    duplicate_two = dict(duplicate_one)
    duplicate_two["@id"] = "https://example.com/event/exhibition-b"
    duplicate_two["url"] = "https://example.com/event/exhibition-b"
    duplicate_two["startDate"] = "2026-07-02"

    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/exhibition-a",
            duplicate_one["name"],
            duplicate_one["startDate"],
            duplicate_one["endDate"],
            "Remscheid",
            "Kunsthalle",
            None,
            duplicate_one["@type"],
            duplicate_one["url"],
            None,
            json.dumps(duplicate_one, ensure_ascii=False),
        ),
    )
    cursor.execute(
        "INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            "schema:https://example.com/event/exhibition-b",
            duplicate_two["name"],
            duplicate_two["startDate"],
            duplicate_two["endDate"],
            "Remscheid",
            "Kunsthalle",
            None,
            duplicate_two["@type"],
            duplicate_two["url"],
            None,
            json.dumps(duplicate_two, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()

    personas_path.write_text(json.dumps([
        {
            "id": "persona_01",
            "name": "Leonie Hartmann",
            "dimensions": {
                "audience": {"students": 1.0},
                "style": {"alternative": 1.0},
                "emotion": {"exciting": 1.0},
                "environment": {"indoor": 1.0},
                "vibes": {"edgy": 1.0},
                "activity": 0.2,
                "social_distance": 0.8,
                "participation": 0.2,
            },
        }
    ], ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(backend_app, "DB_PATH", db_path)
    monkeypatch.setattr(backend_app, "PERSONAS_PATH", personas_path)

    client = backend_app.app.test_client()

    response = client.get("/api/recommendations?persona_id=persona_01&limit=10")
    payload = response.get_json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["count"] == 1
    assert payload["events"][0]["title"] == "Summer Exhibition"