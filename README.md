# Event Recommendation System

Das System sammelt Events automatisch von remscheid-live.de, bereitet sie strukturiert auf und stellt sie über eine Web-Oberfläche mit **Persona-basierten Empfehlungen** bereit.

## Was ist enthalten?

-  **Web-Scraper**: Automatische Erfassung von Events mittels Playwright und Custom-Parsern
-  **Datenverarbeitung**: Normalisierung zu Raw- und Schema.org-Format
-  **SQLite-Pipeline**: Strukturierte Datenspeicherung mit Abfragemöglichkeiten
-  **REST API**: Flask-basierte API für Event-Abfragen und Persona-Auswahl
-  **Persona-System**: Zielgruppen-Profiling mit gewichteter Ähnlichkeitsberechnung
-  **Responsive UI**: Moderne Web-Oberfläche mit Filterung und Persona-Auswahl

## Projektstruktur

```
recommender_system/
├── backend/                      # Flask-Server & API
│   └── app.py                   # REST-API und Frontend-Auslieferung
│
├── scraper/                      # Event-Extraktion & Normalisierung
│   ├── models.py                # Datenklassen (Event, Venue, Pricing, TimeInfo, DateInfo)
│   ├── parsers.py               # Deutsche Text-Parser (Daten, Zeiten, Preise, Adressen)
│   ├── schema_converter.py       # Konvertierung zu Schema.org JSON-LD
│   └── __init__.py              # Package-Initialisierung
│
├── scripts/                      # ETL-Pipeline & Utility-Scripts
│   ├── scrape_events.py         # Haupteinstieg für Web-Scraping von remscheid-live.de
│   ├── enrich_events.py         # Event-Anreicherung mit LLM-Features (optional)
│   ├── enrich_personas.py       # Persona-Profile erweitern
│   ├── data/
│   │   └── combine_events.py    # Mehrere Scrape-Läufe zusammenfügen
│   └── db/
│       ├── load_db.py           # Schema-Events in SQLite laden
│       ├── manage_db.py         # DB-Utilities (stats, reset, delete)
│       └── debug_db.py          # Debug-Helfer für DB-Modul
│
├── utils/                        # Business-Logik & Matching
│   ├── database.py              # SQLite-Schema und Event-Persistierung
│   ├── event_scoring.py         # Feature-Scoring für Event-Attributes
│   └── matching.py              # Gewichtete Cosinus-Similarität für Persona-Event-Matching
│
├── web/                          # Frontend
│   ├── index.html               # Responsive Web-App (HTML5)
│   ├── styles.css               # Modernes CSS mit mobile-first Design
│   └── [assets via Flask]       # JS wird inline in HTML geladen
│
├── data/                         # Scrape-Output & Datenbank
│   ├── remscheid-live/          # Events pro Scrape-Datum (JSON)
│
├── tests/                        # Unit & Integration Tests
│   ├── conftest.py              # Pytest-Konfiguration
│   ├── test_backend_app.py      # API-Tests
│   ├── test_parsers.py          # Parser-Unit-Tests
│   └── test_schema_converter.py # Schema-Konvertierungs-Tests
│
├── plan/                         # Architektur & Planung
│   ├── system_plan_v1.md        # Vision, Ziele, Scope (KulturNavi v1)
│   └── system_plan_interactive.md
│
├── personas.json                # Vordefinierte Personas mit Präferenzen
├── environment.yml              # Conda-Abhängigkeiten
├── README.md                    # Dieses Dokument
└── events.db                    # SQLite-Datenbank (wird bei load_db.py erstellt)

## Schnellstart

Das Projekt nutzt **Conda** für Umgebungsmanagement und installiert alle Abhängigkeiten über `environment.yml`.

### Voraussetzungen
- Conda installiert ([Link](https://conda.io/projects/conda/en/latest/user-guide/install/index.html))
- Python 3.11+

### Installationsschritte

**1. Conda-Environment erstellen**

```bash
conda env create -f environment.yml
```

**2. Environment aktivieren**
```bash
conda activate remscheid
```

**3. Playwright-Browser installieren** (für Web-Scraper)
```bash
python -m playwright install chromium
```

**4. Events von remscheid-live.de scrapen**
```bash
python scripts/scrape_events.py
```
→ Speichert Events in `data/remscheid-live/` (JSON, organisiert nach Datum)

**5. (Optional) Mehrere Scrape-Läufe kombinieren**
```bash
python scripts/data/combine_events.py
```

**6. Datenbank initialisieren**
```bash
python scripts/db/load_db.py
```
→ Konvertiert und lädt Events in SQLite (`events.db`)

**7. API & Frontend starten**
```bash
python backend/app.py
```

**Browser öffnen:** `http://localhost:5000`

### Datenbank verwalten

Utility-Scripts für Datenbank-Management:

```bash
# Datenbank-Statistiken anzeigen
python scripts/db/manage_db.py stats

# Datenbank zurücksetzen
python scripts/db/manage_db.py reset

# Debug-Informationen
python scripts/db/debug_db.py
```

## API-Endpunkte

Der Flask-Server bietet folgende REST-Endpunkte:

| Endpoint | Methode | Beschreibung |
|----------|---------|-------------|
| `/api/events` | `GET` | Events abrufen (optional mit Filtern: `date`, `city`, `persona_id`) |
| `/api/events/<id>` | `GET` | Event-Detail abrufen |
| `/api/personas` | `GET` | Alle Personas abrufen |
| `/api/personas/<id>/rank` | `POST` | Events für eine Persona ranken (Cosinus-Similarität) |
| `/api/cities` | `GET` | Verfügbare Städte abrufen |
| `/api/stats` | `GET` | Statistiken (Event-Count, Venues, Datum-Range) |
| `/` | `GET` | Frontend (HTML/CSS/JS) |


## Persona-System

Das Projekt nutzt ein **Multi-Persona-Empfehlungssystem** mit gewichteter Cosinus-Ähnlichkeit für relevante, personalisierte Empfehlungen.

### Wie es funktioniert

1. **Personas definieren**: Jede Persona hat ein detailliertes Profil mit Präferenzen
2. **Event-Features**: Jedes Event erhält ein Multi-Dimensionales Feature-Profil
3. **Similaritäts-Ranking**: Cosinus-Ähnlichkeit zwischen Persona und Event wird berechnet
4. **Benutzerdefinierte Gewichte**: Verschiedene Feature-Gruppen können gewichtet werden

### Feature-Gruppen

Features werden in Kategorien organisiert (alle optional gewichtbar):

- **audience**: families, teenagers, young_adults, seniors, students, tourists, couples, singles, friends, locals, adults
- **style**: classic, contemporary, alternative, mainstream, minimalist, luxurious
- **emotion**: joyful, humorous, romantic, dramatic, melancholic, exciting, relaxing
- **environment**: urban, nature, indoor, outdoor, historic, industrial
- **vibes**: instagrammable, spiritual, retro, futuristic, edgy, bohemian, surreal, elegant, mystical, playful, dark, raw, cozy
- **activity**: scalar value (0.0-1.0)
- **outdoor_affinity**: scalar value (0.0-1.0)
- **social_distance**: scalar value (0.0-1.0)
- **participation**: scalar value (0.0-1.0)

### Personas in personas.json

Beispiel-Struktur einer Persona:

```json
{
  "id": "persona_01",
  "display": {
    "name": "Leonie",
    "quote": "Ich mag Abende, die noch ein bisschen nachhallen.",
    "description": "Leonie fühlt sich dort wohl, wo Atmosphäre, Ideen und Menschen zusammenkommen...",
    "avatarStyle": ["#8b5cf6", "#22d3ee"]
  },
  "preferences": {
    "liked_genres": ["Poetry Slam", "Kabarett", "Schauspiel", ...],
    "disliked_genres": ["Schlager", "Party", ...]
  },
  "recommendation_profile": {
    "tags": ["culture_enthusiast", "reflective", ...],
    "behavior": {
      "planning_style": "MIXED",
      "group_preference": "SMALL_GROUP",
      "companion_preference": "FRIENDS"
    }
  },
  "feature_preferences": {
    "audience": { "families": 0.12, "young_adults": 0.84, ... },
    "style": { ... },
    ...
  }
}
```

### Anpassung & Erweiterung

- **Standard-Personas**: In `personas.json` vordefiniert
- **Dynamische Features**: Personas können zur Laufzeit erweitert werden (`enrich_personas.py`)
- **Display**: Name, Zitat, Beschreibung, Motivationen
- **Preferences**: Lieblingsgenres und Genres zum Vermeiden
- **Recommendation Profile**: Tags und Verhaltensprofile
- **Feature Preferences**: Gewichtung nach Zielgruppe, Stil, Emotion, Umgebung, etc.

### Frontend-UI
- Persona-Karten mit visuellen Highlights (klickbar)
- Filter nach Stadt, Datum und Suchbegriff
- Event-Listing mit Titel, Ort, Datum, Uhrzeit, Preis und Bildern
- Persona-Auswahl (visuell, keine Event-Filterung**)

## Development & Testing

### Tests ausführen

```bash
# Alle Tests
python -m pytest -v

# Nur spezifische Test-Suite
python -m pytest tests/test_parsers.py -v
python -m pytest tests/test_backend_app.py -v

# Mit Coverage-Report
python -m pytest --cov=scraper --cov=utils tests/
```

### Nützliche Kommandos

**Scraper (mit Optionen):**
```bash
# Mit spezifischem Datum
python scripts/scrape_events.py --date 2026.06.25

# Browser sichtbar (Debug)
python scripts/scrape_events.py --headed

# Custom Output-Verzeichnis
python scripts/scrape_events.py --output data/my-scrape/
```

**Datenbank-Management:**
```bash
# DB-Statistiken
python scripts/db/manage_db.py stats

# Datenbank zurücksetzen
python scripts/db/manage_db.py reset

# Debug-Informationen
python scripts/db/debug_db.py
```

## Architektur

### Datenpipeline

```
remscheid-live.de
       ↓
    Scraper (Playwright)
       ↓
Raw JSON (denormalisiert)
       ↓
Parser (deutsche Text-Normalisierung)
       ↓
Event-Modelle (Dataclasses)
       ↓
Schema Converter
       ↓
Schema.org JSON-LD
       ↓
SQLite Loader
       ↓
SQLite Database (events.db)
```

### Empfehlungs-Engine

```
User wählt Persona
       ↓
Persona-Profil geladen
       ↓
Alle Events als Feature-Vektoren
       ↓
Cosinus-Ähnlichkeit berechnen
       ↓
Top N Events nach Score
       ↓
Frontend-Anzeige
```

## Datenformat

### Scrape-Output (pro Verzeichnis)

- `events.json`: Raw/normalisiertes Format
- `events.schema.json`: Schema.org JSON-LD Format
- `metadata.json`: Laufzeit-Metadaten und Verteilungsstatistiken

### SQLite-Schema

Haupttabelle: `events` (SQLite)

Wichtige Spalten:

- `id` (TEXT PRIMARY KEY) — eindeutiger Event-Identifier (häufig `schema:<@id|url>`)
- `title`, `start_date`, `end_date` (TEXT)
- `city`, `venue`, `category`, `schema_type`, `url` (TEXT)
- `opening_hours` (TEXT), `opening_hours_spec` (TEXT)
- `data` (TEXT) — komplettes Schema.org‑JSON für das Event; LLM‑Anreicherungen wie `ai_features` werden innerhalb dieses JSON gespeichert
- `source_metadata` (TEXT) — z. B. Scrape‑Datum, Parser‑Version

Indizes:

- `idx_start_date` auf `start_date`
- `idx_city` auf `city`

## Technologie-Stack

| Komponente | Technologie |
|------------|-----------|
| **Backend** | Flask 2.3.0, Flask-CORS |
| **Scraping** | Playwright 1.40, BeautifulSoup4 4.12.2 |
| **Datenverarbeitung** | Pandas 2.3.0, NumPy 2.3.0 |
| **Matching** | Scikit-learn 1.5.2 (Cosinus-Ähnlichkeit) |
| **Datenbank** | SQLite 3 |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript |
| **Testing** | Pytest 8.0.0 |
| **Umgebung** | Conda, Python 3.11 |

## Dokumentation & Planung

- [System Plan v1](plan/system_plan_v1.md) – Vision, Ziele, Scope für KulturNavi
- [Interactive Plan](plan/system_plan_interactive.md) – Detaillierte Implementierungsplanung
- [Prompts & Research](prompts/) – LLM-Prompts für Entwicklung und Anreicherung
