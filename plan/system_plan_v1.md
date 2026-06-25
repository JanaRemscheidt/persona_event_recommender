# System Plan v1: Local Recommendation Engine for Cultural Events

> **Region:** Remscheid and the Bergisches Städtedreieck (Remscheid, Solingen, Wuppertal)
> **Working Title:** *KulturNavi* — Dein Kulturkompass fürs Bergische
> **Version:** 1.0 (Draft)
> **Date:** 2026-02-25

---

## 1. Project Vision

### 1.1 Problem Statement

The Bergisches Städtedreieck offers a rich cultural landscape — from theater and concerts at the Teo Otto Theater, to exhibitions at the Deutschen Röntgen-Museum, jazz clubs in Wuppertal, and blade-smithing workshops in Solingen. However, discoverability is fragmented:

- Event information is scattered across individual venue websites, Facebook pages, local newspapers, and municipal portals.
- There is no unified, personalized discovery experience.
- Smaller cultural organizers have limited marketing reach.
- Residents and visitors often miss events they would enjoy simply because they never hear about them.

### 1.2 Vision Statement

**KulturNavi** is a local recommendation engine that unifies cultural event data from the Bergisches Städtedreieck and delivers personalized, context-aware recommendations to residents and visitors — helping people discover the culture next door.

### 1.3 Goals

| # | Goal | KPI |
|---|------|-----|
| G1 | Increase discoverability of local cultural events | ≥ 80% of active events in the region indexed |
| G2 | Deliver relevant, personalized recommendations | Click-through rate on recommendations ≥ 15% |
| G3 | Support small and independent organizers | ≥ 50 independent organizers onboarded in Year 1 |
| G4 | Encourage cultural exploration beyond the familiar | ≥ 20% of clicked recommendations are "serendipity" suggestions |
| G5 | Respect user privacy | Full GDPR compliance, privacy-by-design |

### 1.4 Scope

**In scope:**
- Cultural events: concerts, theater, exhibitions, film, lectures, readings, festivals, workshops, guided tours
- Geographic area: Remscheid, Solingen, Wuppertal (expandable to broader Bergisches Land)
- Web-based responsive application (PWA)
- Personalized recommendations for registered users
- Anonymous browsing for non-registered users

**Out of scope (v1):**
- Native mobile apps
- Ticket purchasing / payment processing
- Social networking features (friend lists, messaging)
- Events outside the cultural domain (sport, business conferences)

---

## 2. Stakeholder Analysis

### 2.1 End Users

| Persona | Description | Needs |
|---------|-------------|-------|
| **Anna, 34** | Young professional in Remscheid, enjoys theater and live music | Quick "What's on tonight?" view; personalized weekly digest |
| **Mehmet, 52** | Family father in Solingen, interested in family-friendly events | Filter by family-friendly, free events, weekend activities |
| **Lisa, 22** | Student in Wuppertal, tight budget, open to trying new things | Free/cheap events, serendipity recommendations, map-based discovery |
| **Thomas, 67** | Retired, active in local cultural associations | Classical concerts, exhibitions, easy-to-use interface, large text |
| **Tourist** | Visiting the region, no account | "Best of this weekend" without sign-up, map view, multilingual (DE/EN) |

### 2.2 Event Providers

- **Municipal cultural offices** (Kulturamt Remscheid, Solingen, Wuppertal)
- **Major venues** (Teo Otto Theater, Historische Stadthalle Wuppertal, Kunstmuseum Solingen)
- **Independent organizers** (small clubs, art collectives, reading circles)
- **Tourism boards** (Bergisches Land Tourismus GmbH)

### 2.3 System Operators

- **Initial operator:** University project / research prototype (WHS Remscheid campus)
- **Potential handover:** Municipal cultural office or regional cultural association

---

## 3. Functional Requirements

### 3.1 Event Data Model

```
Event
├── id: UUID
├── title: String (required)
├── description: Text/Markdown (required)
├── categories: [Category] (≥1 required)
│   └── enum: CONCERT, THEATER, EXHIBITION, FILM, LECTURE,
│             READING, FESTIVAL, WORKSHOP, GUIDED_TOUR, OTHER
├── tags: [String] (optional, free-form)
├── start_datetime: DateTime (required)
├── end_datetime: DateTime (optional)
├── recurrence: RecurrenceRule (optional, iCal RRULE format)
├── venue: Venue (required)
│   ├── name: String
│   ├── address: StructuredAddress
│   ├── coordinates: LatLng (auto-geocoded)
│   └── accessibility: AccessibilityInfo
├── organizer: Organizer (required)
│   ├── name: String
│   ├── contact_email: Email
│   └── website: URL
├── pricing: PricingInfo
│   ├── type: enum(FREE, PAID, DONATION, MIXED)
│   ├── min_price: Decimal (optional)
│   ├── max_price: Decimal (optional)
│   └── concessions: String (optional)
├── media: [MediaAttachment]
│   ├── thumbnail: ImageURL (recommended)
│   └── gallery: [ImageURL]
├── age_suitability: enum(ALL_AGES, FAMILY, YOUTH_14, ADULT_16, ADULT_18)
├── language: enum(DE, EN, BILINGUAL, OTHER)
├── status: enum(SCHEDULED, CANCELLED, POSTPONED, SOLDOUT)
├── source: DataSource (for provenance tracking)
├── created_at: DateTime
└── updated_at: DateTime
```

### 3.2 Recommendation Engine

#### 3.2.1 Strategy: Hybrid Approach

The engine uses a **three-layer hybrid strategy**:

```
┌─────────────────────────────────────────────┐
│           Recommendation Pipeline           │
├─────────────────────────────────────────────┤
│                                             │
│  Layer 1: CONTENT-BASED FILTERING           │
│  ├── Category match (user prefs ↔ event)    │
│  ├── Tag similarity (TF-IDF / embeddings)   │
│  ├── Location proximity                     │
│  └── Price range compatibility              │
│                                             │
│  Layer 2: COLLABORATIVE FILTERING           │
│  ├── User-user similarity (implicit)        │
│  ├── Item-item similarity                   │
│  └── Matrix factorization (LightFM)         │
│                                             │
│  Layer 3: CONTEXTUAL BOOSTING               │
│  ├── Temporal: upcoming events get boost     │
│  ├── Weather: indoor events on rainy days    │
│  ├── Serendipity: 20% exploration factor    │
│  └── Popularity: trending events get boost   │
│                                             │
│  → Final ranked list with diversity filter   │
└─────────────────────────────────────────────┘
```

#### 3.2.2 Cold-Start Strategy

| Scenario | Strategy |
|----------|----------|
| **New user, no prefs** | Popularity-based + "What's happening this weekend" |
| **New user, with prefs** | Content-based on stated preferences (onboarding quiz) |
| **New event, no history** | Content-based similarity to existing events; category boost |
| **Low-activity user** | Blend content-based with trending events |

#### 3.2.3 Recommendation Outputs

| Output | Channel | Frequency |
|--------|---------|-----------|
| Homepage "For You" feed | Web app | Real-time |
| "Happening Now / Tonight" | Web app | Real-time |
| "This Weekend" highlights | Web app | Updated daily |
| Weekly digest email | Email | Weekly (configurable) |
| Category deep-dives | Web app | On demand |

### 3.3 Search & Discovery

- **Full-text search** across titles, descriptions, venue names, organizer names
- **Faceted filters:** date range, category, price (free/paid/range), distance from location, accessibility, age suitability
- **Map view:** Interactive map with clustered event pins, venue markers
- **Calendar view:** Day/week/month calendar of events
- **Quick views:** "Tonight", "This weekend", "Free events", "Family-friendly"

### 3.4 User Features

| Feature | MVP | Phase 2 | Phase 3 |
|---------|:---:|:-------:|:-------:|
| Browse events (list, map, calendar) | ✅ | | |
| Full-text search + filters | ✅ | | |
| User registration / login | ✅ | | |
| Preference profile (categories, location, budget) | ✅ | | |
| Personalized "For You" recommendations | ✅ | | |
| Bookmark / wishlist | ✅ | | |
| "Quick views" (tonight, weekend, free) | ✅ | | |
| Weekly email digest | | ✅ | |
| Mark "going" / "interested" | | ✅ | |
| Calendar export (ICS) | | ✅ | |
| Ratings & reviews | | | ✅ |
| Social sharing (link, QR) | | | ✅ |
| Push notifications | | | ✅ |

### 3.5 Provider Features

| Feature | MVP | Phase 2 |
|---------|:---:|:-------:|
| Event submission form | ✅ | |
| Edit / cancel own events | ✅ | |
| Provider dashboard (views, bookmarks) | | ✅ |
| Bulk import (CSV) | | ✅ |
| Promotion / boost events | | ✅ |

### 3.6 Admin Features

| Feature | MVP | Phase 2 |
|---------|:---:|:-------:|
| Event moderation queue | ✅ | |
| User management | ✅ | |
| System analytics dashboard | | ✅ |
| Data source management | | ✅ |

---

## 4. Non-Functional Requirements

### 4.1 Performance

| Metric | Target |
|--------|--------|
| Page load time (first meaningful paint) | < 1.5 s |
| Search response time | < 500 ms |
| Recommendation generation | < 1 s (pre-computed, served from cache) |
| Concurrent users (MVP) | 100 |
| Total events in system | 500–2,000 at any time |

### 4.2 Scalability

- MVP: Single-server deployment (sufficient for regional use)
- Recommendation model retrained nightly via batch job
- Horizontal scaling deferred to post-MVP

### 4.3 Availability

- Target: 99% uptime (allows ~3.6 days downtime/year)
- Graceful degradation: If recommendation engine is unavailable, fall back to popularity-based + recency sort

### 4.4 Security & Privacy

- **Authentication:** Email + password; optional OAuth (Google)
- **Authorization:** RBAC with roles: `anonymous`, `user`, `provider`, `admin`
- **GDPR compliance:**
  - Opt-in consent for personalization
  - Data export (Art. 20) and deletion (Art. 17) endpoints
  - Cookie consent banner (essential cookies only by default)
  - Anonymized analytics (no PII in analytics pipeline)
  - Privacy policy in German
- **Data retention:** Interaction data anonymized after 12 months; account data deleted 30 days after account deletion request

### 4.5 Internationalization

- **Primary language:** German (DE)
- **Secondary language:** English (EN) — UI only, event content stays in original language
- All dates in `dd.MM.yyyy` / `HH:mm` format for DE locale
- Currency: EUR

### 4.6 Accessibility

- WCAG 2.1 AA compliance
- Semantic HTML, ARIA labels
- Keyboard-navigable
- Minimum contrast ratio 4.5:1
- Responsive: mobile-first, 320px–1920px

---

## 5. Data Sources & Ingestion

### 5.1 Initial Data Sources (MVP)

| Source | Method | Priority | Notes |
|--------|--------|----------|-------|
| Manual provider entry | Web form | P0 | Core channel for providers |
| Kulturamt Remscheid | Manual import / API | P0 | Key partnership |
| Teo Otto Theater | Web scrape / RSS | P1 | Major venue |
| Historische Stadthalle Wuppertal | Web scrape / API | P1 | Major venue |
| Kunstmuseum Solingen | Web scrape | P1 | Key cultural institution |
| Facebook Events (local pages) | Facebook Graph API | P2 | Rate limits; user consent required |
| Bergische Morgenpost / rga | RSS / scrape (events section) | P2 | Local newspaper event listings |

### 5.2 Ingestion Pipeline

```
Sources → Fetcher (per source) → Normalizer → Deduplicator → Enricher → Event Store
                                                                  │
                                                    ┌─────────────┤
                                                    ▼             ▼
                                              Geocoding    Category
                                             (Nominatim)  Classifier
                                                          (NLP / rules)
```

- **Fetcher:** Source-specific adapters (scrapers, API clients, RSS readers)
- **Normalizer:** Maps source-specific fields to unified Event schema
- **Deduplicator:** Title + date + venue fuzzy matching (Levenshtein + date proximity)
- **Enricher:** Auto-geocoding, auto-categorization via keyword rules + NLP
- **Schedule:** Hourly ingestion for API sources; daily for scraped sources

### 5.3 External API Usage

| API | Purpose | Cost |
|-----|---------|------|
| OpenStreetMap Nominatim | Geocoding addresses → coordinates | Free (self-hostable) |
| OpenWeatherMap | Weather context for recommendations | Free tier (1,000 calls/day) |
| VRR / ÖPNV API | Public transport travel times | Free (open data) |

---

## 6. Technical Architecture

### 6.1 Architecture Decision: Modular Monolith

For the MVP, a **modular monolith** is chosen — a single deployable unit with well-separated internal modules. This balances simplicity with future extractability.

```
┌──────────────────────────────────────────────────────────┐
│                      KulturNavi                          │
│                                                          │
│  ┌────────────┐  ┌────────────┐  ┌─────────────────┐    │
│  │  Frontend   │  │   API      │  │  Admin Panel    │    │
│  │  (Vue.js    │  │  (FastAPI) │  │  (Vue.js)       │    │
│  │   SPA/PWA)  │  │            │  │                 │    │
│  └──────┬─────┘  └──────┬─────┘  └────────┬────────┘    │
│         │               │                  │             │
│         └───────────────┼──────────────────┘             │
│                         │                                │
│  ┌──────────────────────┴──────────────────────────┐     │
│  │              Application Layer                   │     │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────────────┐ │     │
│  │  │  Event   │ │  User    │ │ Recommendation   │ │     │
│  │  │  Module  │ │  Module  │ │ Module           │ │     │
│  │  └──────────┘ └──────────┘ └──────────────────┘ │     │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────────────┐ │     │
│  │  │  Search  │ │ Ingestion│ │ Notification     │ │     │
│  │  │  Module  │ │ Module   │ │ Module           │ │     │
│  │  └──────────┘ └──────────┘ └──────────────────┘ │     │
│  └─────────────────────────────────────────────────┘     │
│                         │                                │
│  ┌──────────────────────┴──────────────────────────┐     │
│  │              Data Layer                          │     │
│  │  ┌────────────────┐  ┌────────────┐             │     │
│  │  │ PostgreSQL     │  │  Redis     │             │     │
│  │  │ + PostGIS      │  │  (Cache)   │             │     │
│  │  └────────────────┘  └────────────┘             │     │
│  │  ┌────────────────┐  ┌────────────┐             │     │
│  │  │ Meilisearch    │  │ File Store │             │     │
│  │  │ (Full-text)    │  │ (Images)   │             │     │
│  │  └────────────────┘  └────────────┘             │     │
│  └─────────────────────────────────────────────────┘     │
└──────────────────────────────────────────────────────────┘
```

### 6.2 Technology Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| **Frontend** | Vue.js 3 + Vite (PWA) | Reactive, lightweight, excellent DX |
| **Map** | Leaflet + OpenStreetMap tiles | Free, no API key required, good community |
| **Backend API** | Python 3.12 + FastAPI | Async, fast, automatic OpenAPI docs |
| **ORM** | SQLAlchemy 2.0 + Alembic | Mature, supports PostGIS via GeoAlchemy2 |
| **Database** | PostgreSQL 16 + PostGIS 3.4 | Spatial queries, mature, reliable |
| **Search** | Meilisearch | Typo-tolerant, fast, simple setup, open source |
| **Cache** | Redis 7 | Recommendation cache, session store |
| **Recommendation** | Python (scikit-learn, LightFM) | Lightweight, sufficient for regional scale |
| **NLP** | spaCy (de_core_news_md) | German NLP for event text processing |
| **Task Queue** | Celery + Redis broker | Ingestion jobs, model retraining, email sending |
| **Email** | SMTP (configurable) | Weekly digest, notifications |
| **Auth** | FastAPI-Users + JWT | Simple, well-maintained |
| **Deployment** | Docker Compose | Single-machine deployment for MVP |
| **CI/CD** | GitHub Actions | Automated tests, linting, deployment |
| **Monitoring** | Prometheus + Grafana | Lightweight, self-hosted |

### 6.3 API Design (Key Endpoints)

```
# Events
GET    /api/v1/events                    # List/search events (with filters)
GET    /api/v1/events/{id}               # Event detail
POST   /api/v1/events                    # Create event (provider)
PUT    /api/v1/events/{id}               # Update event (provider/admin)
DELETE /api/v1/events/{id}               # Delete event (provider/admin)

# Recommendations
GET    /api/v1/recommendations           # Personalized feed
GET    /api/v1/recommendations/tonight   # What's on tonight
GET    /api/v1/recommendations/weekend   # This weekend's highlights
GET    /api/v1/recommendations/explore   # Serendipity suggestions

# Users
POST   /api/v1/auth/register             # Register
POST   /api/v1/auth/login                # Login (JWT)
GET    /api/v1/users/me                  # Profile
PUT    /api/v1/users/me/preferences      # Update preferences
GET    /api/v1/users/me/bookmarks        # Bookmarked events
POST   /api/v1/users/me/bookmarks/{id}   # Bookmark an event
DELETE /api/v1/users/me/bookmarks/{id}   # Remove bookmark

# Search
GET    /api/v1/search?q=...&category=... # Full-text search with facets

# Admin
GET    /api/v1/admin/moderation          # Pending events
POST   /api/v1/admin/moderation/{id}     # Approve/reject event
GET    /api/v1/admin/analytics           # System analytics

# Data Export (GDPR)
GET    /api/v1/users/me/export           # Export personal data
DELETE /api/v1/users/me                  # Delete account + data
```

---

## 7. Data Privacy & Ethics

### 7.1 Privacy-by-Design Principles

1. **Data minimization:** Collect only what's needed. No tracking without consent.
2. **Purpose limitation:** User data used only for recommendations and account management.
3. **Anonymization:** All analytics aggregated and anonymized. No PII in recommendation model training data.
4. **Transparency:** Clear privacy policy (DE). "Why was this recommended?" explanation per event.
5. **User control:** Preference management, data export, account deletion at any time.

### 7.2 Ethical Recommendation Guardrails

| Concern | Mitigation |
|---------|-----------|
| Filter bubble | 20% serendipity factor; "Explore something new" section |
| Small organizer bias | No paid boost in MVP; all organizers ranked equally by relevance |
| Popularity bias | Cap popularity weight at 15% of ranking score |
| Transparency | "Recommended because you like [category]" labels |
| Audit | Quarterly bias report: category distribution, organizer diversity |

---

## 8. MVP Definition

### 8.1 MVP Scope (Phase 1) — Target: 12 weeks

**Core Features:**
1. Event browsing: list view + map view + calendar view
2. Full-text search with filters (date, category, distance, price, accessibility)
3. User registration, login, preference profile
4. Content-based recommendations ("For You" feed)
5. Quick views: "Tonight", "This Weekend", "Free Events"
6. Bookmarking
7. Event submission form for providers
8. Admin moderation of submitted events
9. Responsive PWA (mobile + desktop)
10. Manual event data import from 3 key sources

**Not in MVP:**
- Collaborative filtering (requires user interaction data)
- Email digests
- Ratings, reviews, social features
- External API integrations (weather, transit)
- Provider analytics dashboard

### 8.2 Phased Roadmap

```
Phase 1 (MVP)         Phase 2              Phase 3              Phase 4
12 weeks              8 weeks              8 weeks              Ongoing
─────────────         ──────────           ──────────           ──────────
✓ Core browsing       • Collab. filtering  • Ratings/reviews    • Native app
✓ Content-based recs  • Email digests      • Social sharing     • Multi-region
✓ Search + filters    • Calendar export    • Push notifications • Open API
✓ User accounts       • "Going/Interested" • Provider analytics • Tourism
✓ Provider submission • Weather-aware recs • Advanced analytics   integration
✓ Admin moderation    • Transit times      • Promotion tools
✓ PWA                 • Bulk CSV import    • Multilingual (EN)
✓ 3 data sources      • 5+ data sources   • Bias audit reports
```

---

## 9. Risk Register

| # | Risk | Impact | Likelihood | Mitigation |
|---|------|--------|-----------|------------|
| R1 | Insufficient event data at launch | High | High | Pre-populate with manually curated events; partner with Kulturamt early; scrape top 5 venue websites |
| R2 | Low user adoption | High | Medium | Integrate with municipal website; social media campaign; QR posters at venues |
| R3 | Cold-start: poor initial recommendations | Medium | High | Use content-based + popularity fallback; onboarding preference quiz |
| R4 | GDPR non-compliance | Critical | Low | Legal review before launch; privacy-by-design; minimal data collection |
| R5 | Web scraping legal issues | Medium | Medium | Prioritize official APIs and partnerships; scraping only public data with robots.txt compliance |
| R6 | Scope creep | High | High | Strict MVP definition above; say no to features not in Phase 1 |
| R7 | Single developer / bus factor | High | Medium | Comprehensive documentation; clean code practices; automated tests |

---

## 10. Project Timeline (MVP)

| Week | Milestone |
|------|-----------|
| 1–2 | Project setup, database schema, data model, dev environment |
| 3–4 | Backend: Event CRUD API, user auth, provider submission |
| 5–6 | Data ingestion pipeline (3 sources), deduplication, geocoding |
| 7–8 | Recommendation engine v1 (content-based), search integration |
| 9–10 | Frontend: browsing views (list, map, calendar), search UI, user profile |
| 11 | Frontend: recommendations UI, bookmarks, admin moderation panel |
| 12 | Testing, bug fixes, GDPR review, soft launch |

---

## 11. Open Questions

> These questions should be resolved before implementation begins.

1. **Operating entity:** Is this a university research project, or is there a municipal partner willing to co-operate?
2. **Hosting:** University infrastructure available, or cloud deployment (Hetzner, Netcup — German providers for data sovereignty)?
3. **Initial data partners:** Can we get a formal data agreement with Kulturamt Remscheid?
4. **Budget:** Any budget for hosting, API costs, or design work?
5. **Legal review:** Who will review the privacy policy and GDPR compliance?
6. **Branding:** Is "KulturNavi" the final name, or a working title?
7. **Existing systems:** Does the Kulturamt have an existing event database we can import from?
8. **User research:** Can we conduct interviews with 5–10 potential users before finalizing the UI design?

---

## 12. Deliverables Checklist

- [x] System Plan v1 (this document)
- [ ] Detailed Requirements Specification (SRS)
- [ ] Database ER Diagram
- [ ] API Specification (OpenAPI 3.1)
- [ ] Recommendation Engine Design Document
- [ ] UI/UX Wireframes
- [ ] Privacy Impact Assessment (DPIA)
- [ ] MVP Backlog (User Stories + Acceptance Criteria)
- [ ] Infrastructure & Deployment Plan
- [ ] Test Plan

---

*This is a living document. It will be refined as open questions are resolved and stakeholder feedback is incorporated.*
