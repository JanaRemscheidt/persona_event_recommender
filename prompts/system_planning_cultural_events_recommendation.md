# System Planning Prompt: Local Recommendation Engine for Cultural Events

You are a senior software architect tasked with designing a **local recommendation engine for cultural events**. Your goal is to gather detailed requirements from the stakeholder, propose a system architecture, and produce a comprehensive planning document. Work through the following sections methodically, asking clarifying questions where needed.

---

## 1. Project Vision & Scope

Before diving into technical details, clarify the high-level vision:

1. **Target Region**: Which city, municipality, or region should the engine serve? Is it a single city (e.g., Remscheid), a metropolitan area, or should it be deployable to any locality?
2. **Definition of "Cultural Events"**: Which event categories are in scope?
   - Concerts, theater, opera, ballet
   - Museum exhibitions, gallery openings
   - Film screenings, festivals
   - Lectures, readings, literary events
   - Workshops, maker spaces, creative classes
   - Street art, public installations
   - Religious or traditional cultural celebrations
   - Sports events with cultural significance
   - Other: ___
3. **"Local" Semantics**: What does "local" mean in this context?
   - Events within a fixed radius (e.g., 10 km, 25 km)?
   - Events within administrative boundaries?
   - User-configurable proximity?
4. **Primary Goal**: Is the engine intended to…
   - Increase attendance at underrepresented events?
   - Provide personalized discovery for residents?
   - Support tourism and visitor engagement?
   - Serve as a municipal/public service tool?
   - All of the above?

---

## 2. Stakeholder & User Analysis

Identify all parties involved and their expectations:

### 2.1 End Users (Consumers)
- **Demographics**: Age groups, tech literacy, language preferences (German-only? Multilingual?)
- **Access devices**: Mobile-first? Desktop? Kiosk terminals in public places?
- **User accounts**: Anonymous usage allowed? Optional registration? Mandatory sign-up?
- **Accessibility requirements**: WCAG compliance level? Screen reader support? Easy-language versions?

### 2.2 Event Providers (Producers)
- **Who submits events?**: Venues, artists, municipal offices, third-party aggregators?
- **Submission workflow**: Self-service portal? Bulk import (CSV/API)? Manual curation?
- **Verification & moderation**: Who approves event listings? Automated, manual, or hybrid?
- **Pricing for listing**: Free for all? Freemium with promoted placements? Paid tiers?

### 2.3 Administrators / Operators
- **Who operates the system?**: Municipality, a cultural association, a startup, a university project?
- **Content moderation policies**: What content is prohibited? Dispute resolution process?
- **Analytics & reporting needs**: Dashboards for event popularity, demographic reach, recommendation effectiveness?

---

## 3. Functional Requirements

### 3.1 Event Data Model
Define the core data schema for an event:

| Field | Type | Required | Notes |
|---|---|---|---|
| Title | String | ✅ | Multilingual support? |
| Description | Text | ✅ | Rich text / Markdown? |
| Category / Tags | Enum + Free tags | ✅ | Controlled vocabulary + open tagging |
| Date / Time | DateTime range | ✅ | Recurring events? Multi-day? |
| Venue / Location | Geo-coordinates + Address | ✅ | Indoor/outdoor distinction? |
| Price | Structured (free/paid/range) | ✅ | Currency, concessions, early-bird? |
| Organizer | Reference | ✅ | Link to provider profile |
| Media | Images, Video URLs | ❌ | Thumbnail required? Gallery? |
| Capacity / Availability | Integer | ❌ | Real-time vs. static? |
| Accessibility Info | Structured | ❌ | Wheelchair, hearing loop, etc. |
| Age Suitability | Enum | ❌ | Family-friendly, 18+, etc. |
| Language of Event | Enum | ❌ | German, English, bilingual, etc. |

**Questions to clarify:**
- Should recurring events (e.g., weekly jazz night) be modeled as a series or individual instances?
- Are past events archived and searchable?
- Is there a concept of "event updates" or "cancellations" with notification?

### 3.2 Recommendation Logic
The core of the system — how recommendations are generated:

#### 3.2.1 Input Signals
Which signals feed the recommendation engine?

| Signal | Source | Priority |
|---|---|---|
| Explicit preferences | User profile (genres, price range, times) | High |
| Interaction history | Clicks, bookmarks, attendance confirmations | High |
| Location | GPS / user-set home location | High |
| Social signals | Friends' attendance, shared events | Medium |
| Temporal context | Day of week, season, upcoming holidays | Medium |
| Trending / popularity | Click-through rates, ticket sales | Low–Medium |
| Content similarity | NLP on descriptions, tag overlap | Medium |
| Demographic similarity | Collaborative filtering across similar users | Medium |

#### 3.2.2 Recommendation Strategies
Which strategies should be supported?

- [ ] **Content-based filtering**: Recommend events similar to what the user liked before
- [ ] **Collaborative filtering**: Recommend events liked by similar users
- [ ] **Knowledge-based**: Rule-driven (e.g., "If user likes jazz → suggest blues events nearby")
- [ ] **Hybrid**: Weighted combination of the above
- [ ] **Contextual**: Time-aware, weather-aware, holiday-aware recommendations
- [ ] **Serendipity / Exploration**: Deliberately suggest outside the user's comfort zone to encourage cultural exploration
- [ ] **Cold-start handling**: Strategy for new users with no history (popularity-based? onboarding quiz?)

#### 3.2.3 Output Format
- Ranked list of N events?
- Grouped by category (e.g., "Because you liked Theater…")?
- Daily/weekly digest (email, push notification)?
- Map-based discovery view?
- Calendar integration (ICS export)?

### 3.3 Search & Discovery
Beyond recommendations, what search capabilities are needed?

- Full-text search across event titles and descriptions
- Faceted filtering (date range, category, price, distance, accessibility)
- Map-based browsing with clustering
- "What's happening tonight / this weekend?" quick views
- Saved searches / alerts for new matching events

### 3.4 User Features
- **Bookmarks / Wishlist**: Save events for later
- **Attendance tracking**: Mark "going" / "interested"
- **Ratings & Reviews**: Post-event feedback
- **Social sharing**: Share events via link, social media, QR code
- **Notification preferences**: Email digest frequency, push notification triggers
- **Calendar sync**: Export to Google Calendar, Outlook, Apple Calendar
- **Preference management**: Explicit preference editing (categories, distance, budget)

### 3.5 Provider Features
- **Event CRUD**: Create, read, update, delete events
- **Analytics dashboard**: Views, clicks, bookmarks, recommendation impressions per event
- **Audience insights**: Anonymized demographic data of interested users
- **Promotion tools**: Highlight / boost events in recommendations (paid or earned)

---

## 4. Non-Functional Requirements

### 4.1 Performance
- Expected number of concurrent users?
- Expected number of events in the system at any time? (100s? 1,000s? 10,000s?)
- Recommendation latency target? (< 200 ms? < 1 s?)
- Search response time target?

### 4.2 Scalability
- Single-region deployment initially, with potential multi-region later?
- Horizontal scaling needs?
- Expected growth rate (users per month, events per month)?

### 4.3 Availability & Reliability
- Uptime requirement? (99.9%? Best-effort?)
- Disaster recovery plan?
- Graceful degradation if recommendation engine is unavailable?

### 4.4 Security & Privacy
- **GDPR compliance**: Mandatory for EU deployment. Data minimization, right to erasure, consent management.
- **Authentication**: OAuth2 / OpenID Connect? Social login (Google, Apple)?
- **Authorization**: Role-based access (User, Provider, Admin, Moderator)?
- **Data retention**: How long is user behavior data stored?
- **Anonymization**: Are recommendation models trained on anonymized data only?

### 4.5 Internationalization (i18n)
- Primary language: German
- Secondary languages? English, Turkish, Arabic, others common in the region?
- Right-to-left (RTL) layout support needed?
- Date/time format localization

### 4.6 Accessibility
- WCAG 2.1 AA or AAA compliance?
- Screen reader optimization
- Keyboard navigation
- High-contrast mode
- Easy-language (Leichte Sprache) version?

---

## 5. Data Sources & Integration

### 5.1 Event Data Ingestion
Where does event data come from?

- [ ] **Manual entry** via provider portal
- [ ] **API integrations** with existing platforms (Eventim, Eventbrite, Reservix, etc.)
- [ ] **Web scraping** of venue websites (legal and ethical considerations!)
- [ ] **Municipal data feeds** (open data portals, cultural office databases)
- [ ] **Social media** (Facebook Events, Instagram, Meetup)
- [ ] **RSS / iCal feeds** from venue websites
- [ ] **Partner data exchanges** (tourism boards, regional cultural networks)

### 5.2 Enrichment & External Data
- **Geocoding**: Address → coordinates (OpenStreetMap Nominatim? Google Maps API?)
- **Weather data**: For outdoor event recommendations
- **Public transport**: Travel time calculation (ÖPNV API, Google Directions)
- **Wikipedia / Wikidata**: Artist and venue enrichment
- **Ticketing integration**: Real-time availability from ticketing systems

### 5.3 Deduplication
- Strategy for identifying duplicate events from multiple sources?
- Conflict resolution when sources disagree on event details?

---

## 6. Technical Architecture

### 6.1 High-Level Architecture Options
Present at least two options for discussion:

**Option A — Monolithic Web Application**
- Single deployable unit (e.g., Django/Flask + PostgreSQL)
- Recommendation logic as an in-process module
- Suitable for MVP / small-scale deployment
- Pros: Simple deployment, low operational overhead
- Cons: Harder to scale recommendation engine independently

**Option B — Microservices with Dedicated ML Pipeline**
- Separate services: API Gateway, Event Service, User Service, Recommendation Service, Search Service
- Dedicated ML pipeline for model training (batch) and serving (real-time)
- Suitable for production-grade, scalable deployment
- Pros: Independent scaling, technology flexibility per service
- Cons: Higher operational complexity

**Option C — Serverless / Managed Services**
- Cloud-native with managed databases, serverless functions, managed ML
- Suitable for variable load and cost-optimized operation
- Pros: Pay-per-use, minimal ops
- Cons: Vendor lock-in, cold-start latency

### 6.2 Technology Stack Considerations

| Layer | Options to Discuss |
|---|---|
| Frontend | React / Vue / Svelte / Progressive Web App |
| Mobile | PWA vs. Native (Flutter, React Native) vs. Hybrid |
| Backend API | Python (FastAPI/Django) / Node.js / Go |
| Database | PostgreSQL + PostGIS / MongoDB / hybrid |
| Search Engine | Elasticsearch / Meilisearch / Typesense |
| Recommendation Engine | Python (scikit-learn, LightFM, Surprise) / custom |
| ML Pipeline | MLflow / Kubeflow / simple cron jobs |
| Message Queue | RabbitMQ / Redis Streams / Kafka (if needed) |
| Caching | Redis / Memcached |
| Deployment | Docker + Docker Compose / Kubernetes / Cloud PaaS |
| CI/CD | GitHub Actions / GitLab CI |
| Monitoring | Prometheus + Grafana / ELK Stack |

### 6.3 Geospatial Considerations
- PostGIS for spatial queries?
- Tile-based map rendering (Mapbox, Leaflet + OpenStreetMap)?
- Geofencing for location-based push notifications?

---

## 7. Data Privacy & Ethics

### 7.1 GDPR Compliance Checklist
- [ ] Privacy impact assessment (DPIA)
- [ ] Lawful basis for processing (consent, legitimate interest)
- [ ] Data processing records (Verzeichnis von Verarbeitungstätigkeiten)
- [ ] Cookie consent management
- [ ] Right to access, rectification, erasure, portability
- [ ] Data protection officer (DPO) designation if required
- [ ] Third-party data processing agreements (Auftragsverarbeitungsvertrag)

### 7.2 Ethical Recommendation Design
- **Filter bubble mitigation**: How to avoid reinforcing narrow preferences?
- **Fairness**: Do recommendations equitably represent small vs. large event organizers?
- **Transparency**: Can users understand *why* an event was recommended?
- **Bias auditing**: Regular checks for demographic or geographic bias in recommendations?

---

## 8. MVP Definition

### 8.1 MVP Feature Set (Proposed)
Define the minimum viable product:

1. **Event browsing**: List and map view with basic filtering (date, category, location)
2. **Simple recommendations**: Content-based, using explicit user preferences (selected categories + location)
3. **User accounts**: Registration, login, preference setting
4. **Event submission**: Basic form for providers
5. **Search**: Full-text search with category and date filters
6. **Responsive web app**: Mobile-friendly, no native app yet

### 8.2 Post-MVP Roadmap (Suggested Phases)

| Phase | Features |
|---|---|
| **Phase 2** | Collaborative filtering, interaction history, email digests |
| **Phase 3** | Social features, ratings, reviews, advanced analytics |
| **Phase 4** | Native mobile app, push notifications, calendar sync |
| **Phase 5** | External API integrations, open data feed, tourism features |

---

## 9. Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Insufficient event data at launch | High | High | Pre-populate with scraped/imported data; partner with key venues early |
| Low user adoption | High | Medium | Embed in existing municipal digital offerings; social media campaign |
| Cold-start problem for recommendations | Medium | High | Onboarding questionnaire; popularity-based fallback |
| GDPR violations | Critical | Low | Legal review; privacy-by-design; DPO involvement |
| Recommendation bias / filter bubbles | Medium | Medium | Serendipity factor; diversity metrics in recommendation evaluation |
| Data quality / duplicates | Medium | High | Deduplication pipeline; editorial review process |
| Scope creep | High | High | Strict MVP definition; phased rollout |

---

## 10. Open Questions for Stakeholder

Please answer the following to proceed with detailed technical planning:

1. **Who is the operating entity?** (Municipality, association, startup, university project?)
2. **What is the budget range?** (Affects build-vs-buy and hosting decisions)
3. **What is the target launch date?**
4. **Are there existing systems this must integrate with?** (Municipal website, ticketing, CMS?)
5. **Is there an existing event database to seed the system?**
6. **What are the primary KPIs for success?** (User count, event attendance increase, provider satisfaction?)
7. **Cloud vs. on-premise hosting preference?** (Relevant for data sovereignty)
8. **Are there competing or complementary local platforms already?**
9. **Who are the initial pilot event providers?**
10. **Is there a preference for open-source vs. proprietary components?**

---

## 11. Deliverables Expected from Planning Phase

After requirements are confirmed, the following deliverables should be produced:

- [ ] **Requirements Specification Document** (SRS)
- [ ] **System Architecture Document** (SAD) with diagrams
- [ ] **Data Model / ER Diagram**
- [ ] **API Specification** (OpenAPI/Swagger)
- [ ] **Recommendation Engine Design Document**
- [ ] **Privacy Impact Assessment** (DPIA)
- [ ] **MVP Backlog** (User stories, acceptance criteria, story points)
- [ ] **Infrastructure & Deployment Plan**
- [ ] **Project Timeline & Milestones**
- [ ] **Risk Register**

---

*Use this prompt as the foundation for a structured requirements workshop. Iterate on each section with the stakeholder until all questions are resolved and the scope is clearly defined before proceeding to implementation.*
