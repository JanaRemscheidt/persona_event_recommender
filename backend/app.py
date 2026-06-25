#!/usr/bin/env python3
"""
Flask server to serve events from database to web frontend.
"""

from datetime import date, datetime
import json
import sqlite3
import sys
from pathlib import Path

from flask import Flask, jsonify, request
try:
    from flask_cors import CORS
except ImportError:  # pragma: no cover - optional dependency in local test environments
    def CORS(app):
        return app

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.database import event_occurs_on_date
from utils.matching import DEFAULT_GROUP_WEIGHTS, rank_events_for_persona

WEB_DIR = PROJECT_ROOT / "web"
DB_PATH = PROJECT_ROOT / "events.db"
PERSONAS_PATH = PROJECT_ROOT / "personas.json"

app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")
CORS(app)


def similarity_score_to_display(score: float) -> float:
    """Convert a 0.0-1.0 cosine similarity into a nonlinear 0.0-10.0 display value.

    Uses the user's preferred curve: round((cosine_similarity ** 2) * 10, 1).
    Values outside [0,1] are clamped before mapping.
    """
    bounded = max(0.0, min(1.0, float(score)))
    display = round((bounded ** 2) * 10.0, 1)
    return display


def get_db_connection():
    """Create a database connection"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def load_personas_file(path: Path) -> list[dict]:
    if not path.exists():
        return []

    with open(path, encoding='utf-8') as handle:
        data = json.load(handle)

    if isinstance(data, list):
        return data

    if isinstance(data, dict) and isinstance(data.get('personas'), list):
        return data['personas']

    return []


def save_personas_file(path: Path, personas: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(personas, handle, ensure_ascii=False, indent=2)


def normalize_description_text(text: object) -> str:
    if not isinstance(text, str):
        return ''

    normalized = text.lstrip()
    for prefix in ('Info', 'Infos'):
        if normalized.startswith(prefix):
            remainder = normalized[len(prefix):]
            if not remainder or remainder[0].isspace() or remainder[0] in ':.-–—':
                return remainder.lstrip(' :.-–—')

    return text


def get_combined_personas() -> list[dict]:
    system_personas = load_personas_file(PERSONAS_PATH)

    combined_personas: list[dict] = []
    for persona in system_personas:
        if isinstance(persona, dict):
            combined_personas.append({**persona, 'source': 'system'})

    return combined_personas


@app.route('/api/events', methods=['GET'])
def get_events():
    """
    Get events from database.
    Query parameters:
    - limit: max number of events (optional; when omitted all events are returned)
    - city: filter by city
    - search: search term for title/venue
    - date: filter events that occur on the given date (YYYY-MM-DD)
    """
    try:
        limit = request.args.get('limit', type=int)
        city = request.args.get('city', type=str)
        search = request.args.get('search', type=str)
        date = request.args.get('date', type=str)

        conn = get_db_connection()
        cursor = conn.cursor()

        query = "SELECT data, opening_hours FROM events WHERE 1=1"
        params = []

        if city:
            query += " AND city = ?"
            params.append(city)

        if search:
            search_term = f"%{search}%"
            query += " AND (title LIKE ? OR venue LIKE ?)"
            params.extend([search_term, search_term])

        query += " ORDER BY start_date ASC"
        if (date is None or not date.strip()) and limit is not None and limit > 0:
            query += " LIMIT ?"
            params.append(limit)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()

        events = []
        for row in rows:
            event_data = json.loads(row['data'])
            # If the DB has a precomputed opening_hours (e.g. "immer geöffnet"), inject it
            try:
                db_opening = row['opening_hours']
            except Exception:
                db_opening = None
            if db_opening and 'openingHours' not in event_data:
                event_data['openingHours'] = db_opening
            if date and not event_occurs_on_date(event_data, date):
                continue
            # Convert schema.org format to frontend format
            events.append(convert_schema_to_frontend(event_data))

        if date and limit is not None and limit > 0:
            events = events[:limit]

        return jsonify({
            'success': True,
            'count': len(events),
            'events': events
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/cities', methods=['GET'])
def get_cities():
    """Get list of all cities in database"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT city FROM events WHERE city IS NOT NULL ORDER BY city")
        cities = [row['city'] for row in cursor.fetchall()]
        conn.close()

        return jsonify({
            'success': True,
            'cities': cities
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get database statistics"""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) as total FROM events")
        total = cursor.fetchone()['total']

        cursor.execute("SELECT COUNT(DISTINCT city) as cities FROM events WHERE city IS NOT NULL")
        cities_count = cursor.fetchone()['cities']

        cursor.execute("SELECT COUNT(DISTINCT category) as categories FROM events WHERE category IS NOT NULL")
        categories_count = cursor.fetchone()['categories']

        conn.close()

        return jsonify({
            'success': True,
            'total_events': total,
            'cities': cities_count,
            'categories': categories_count
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/personas', methods=['GET'])
def get_personas():
    """Get available recommendation personas."""
    try:
        if not PERSONAS_PATH.exists():
            return jsonify({
                'success': False,
                'error': f'Personas file not found: {PERSONAS_PATH.name}'
            }), 404

        personas = get_combined_personas()

        return jsonify({
            'success': True,
            'count': len(personas),
            'personas': personas
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/recommendations', methods=['GET'])
def get_recommendations():
    """Get ranked events for a selected persona."""
    try:
        persona_id = request.args.get('persona_id', type=str)
        limit = request.args.get('limit', type=int)
        debug = request.args.get('debug', default='false', type=str).lower() in {'1', 'true', 'yes', 'on'}

        if not persona_id:
            return jsonify({
                'success': False,
                'error': 'persona_id is required'
            }), 400

        if not PERSONAS_PATH.exists():
            return jsonify({
                'success': False,
                'error': f'Personas file not found: {PERSONAS_PATH.name}'
            }), 404

        personas = get_combined_personas()

        persona = next((item for item in personas if item.get('id') == persona_id), None)
        if persona is None:
            return jsonify({
                'success': False,
                'error': f'Persona not found: {persona_id}'
            }), 404

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, data FROM events ORDER BY start_date ASC")
        rows = cursor.fetchall()
        conn.close()

        events = [json.loads(row['data']) for row in rows]
        ranked_events = rank_events_for_persona(
            persona,
            events,
            group_weights=DEFAULT_GROUP_WEIGHTS,
            limit=limit,
            debug=debug,
        )

        response_events = []
        for ranked_item in ranked_events:
            frontend_event = convert_schema_to_frontend(ranked_item['event'])
            frontend_event['match_score'] = ranked_item['score']
            frontend_event['similarity_score'] = similarity_score_to_display(ranked_item['score'])
            frontend_event['match_vector_length'] = ranked_item['vector_length']
            frontend_event['strongest_feature_group'] = ranked_item.get('strongest_feature_group')
            frontend_event['top_shared_features'] = ranked_item.get('top_shared_features', [])
            if debug and 'debug' in ranked_item:
                frontend_event['match_debug'] = ranked_item['debug']
            response_events.append(frontend_event)

        return jsonify({
            'success': True,
            'persona_id': persona_id,
            'count': len(response_events),
            'events': response_events,
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def convert_schema_to_frontend(event: dict) -> dict:
    """
    Convert schema.org Event format to frontend format.
    This normalizes the data structure for the HTML frontend.
    """
    today_date = date.today().isoformat()

    location = event.get('location', {})
    if isinstance(location, dict):
        venue_name = location.get('name', '')
        address = location.get('address', {})
        if isinstance(address, dict):
            venue_city = address.get('addressLocality', '')
        else:
            venue_city = ''
    else:
        venue_name = ''
        venue_city = ''

    # Extract image URL
    image_url = ''
    images = event.get('image', [])
    if isinstance(images, list) and len(images) > 0:
        image_url = images[0]
    elif isinstance(images, str):
        image_url = images

    # Parse organizer
    organizer = event.get('organizer', {})
    if isinstance(organizer, dict):
        organizer_name = organizer.get('name', '')
    else:
        organizer_name = ''

    # Handle offers for pricing
    price_min = None
    price_max = None
    price_note = 'K.A.'
    offers = event.get('offers', [])
    if offers:
        if isinstance(offers, dict):
            offers = [offers]
        for offer in offers:
            if isinstance(offer, dict):
                try:
                    price = offer.get('price')
                    if price:
                        price = float(price)
                        if price_min is None or price < price_min:
                            price_min = price
                        if price_max is None or price > price_max:
                            price_max = price
                except (TypeError, ValueError):
                    pass

    if price_min is not None:
        if price_max and price_max != price_min:
            price_note = f'{price_min:.2f} € - {price_max:.2f} €'
        else:
            price_note = f'{price_min:.2f} €'

    display_date = event.get('startDate', '')
    if display_date and not event.get('endDate'):
        try:
            parsed_start_date = datetime.fromisoformat(str(display_date).replace('Z', '+00:00')).date()
            if parsed_start_date < date.today():
                display_date = today_date
        except (TypeError, ValueError):
            pass

    return {
        'id': event.get('@id') or event.get('url'),
        'title': event.get('name', 'Ohne Titel'),
        'subtitle': normalize_description_text(event.get('description', '')),
        'description': normalize_description_text(event.get('description', '')),
        'date': display_date,
        'end_date': event.get('endDate', ''),
        'occurrences': event.get('occurrences', []),
        'time_start': event.get('startTime', '') if '@type' in event else '',
        'time_end': event.get('endTime', '') if '@type' in event else '',
        'category': event.get('@type', 'Event'),
        'genre': '',
        'venue_name': venue_name,
        'venue_city': venue_city,
        'organizer': organizer_name,
        'url': event.get('url', ''),
        'opening_hours': event.get('openingHours', None),
        'opening_hours_specification': event.get('openingHoursSpecification', None),
        'event_schedule': event.get('eventSchedule', None),
        'image_urls': [image_url] if image_url else [],
        'price_min': price_min,
        'price_max': price_max,
        'price_note': price_note,
        'price_type': 'PAID' if price_min else 'FREE',
        'is_soldout': False,
        'match_score': event.get('match_score'),
        'match_vector_length': event.get('match_vector_length'),
    }


@app.route('/')
def index():
    """Serve the main HTML file"""
    return app.send_static_file('index.html')


if __name__ == '__main__':
    app.run(debug=True, host='localhost', port=5000)
