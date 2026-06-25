"""
remscheid-live.de Event Scraper

Extracts cultural events from https://www.remscheid-live.de/ (either for today or 
a specific date), visits each event's detail page for full data (descriptions, 
images, pricing), and outputs structured JSON.

Usage:
    python scripts/scrape_events.py                 # scrape today's events
    python scripts/scrape_events.py --date 2026.03.11
    python scripts/scrape_events.py --output data/custom/
    python scripts/scrape_events.py --headed
"""

import argparse
import json
import re
import time
import html
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from scraper.models import Event, DateInfo, TimeInfo, VenueInfo, Pricing
from scraper.parsers import (
    classify_category,
    parse_price,
    parse_time,
    parse_venue_location,
    parse_german_date,
    parse_date_range,
)
from scraper.schema_converter import event_to_schema_org

BASE_URL = "https://www.remscheid-live.de"

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
_start_time = None


def _log(msg: str, indent: int = 0):
    """Print a timestamped log message."""
    elapsed = time.time() - _start_time if _start_time else 0
    prefix = "  " * indent
    print(f"[{elapsed:6.1f}s] {prefix}{msg}", flush=True)


def _log_event_summary(event: Event, index: int, total: int):
    """Print a one-line summary of a scraped event."""
    title = (event.title or "???")[:50]
    venue = event.venue_info.venue_name or "?"
    city = event.venue_info.venue_city or "?"
    cat = event.category or "?"
    genre = event.genre or ""
    price = event.pricing.price_type or "?"
    imgs = len(event.image_urls)
    sold = " [SOLD OUT]" if event.is_soldout else ""
    _log(
        f"[{index}/{total}] ✓ \"{title}\" @ {venue} ({city}) "
        f"| {cat}/{genre} | {price} | {imgs} img{sold}"
    )


# ---------------------------------------------------------------------------
# DOM utilities
# ---------------------------------------------------------------------------

def _extract_jsonld(page) -> dict | None:
    """Extract JSON-LD structured data from the page if available."""
    try:
        ld_scripts = page.query_selector_all('script[type="application/ld+json"]')
        for script in ld_scripts:
            raw = script.inner_text()
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("@type") in ("Event", "MusicEvent"):
                return data
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get("@type") in ("Event", "MusicEvent"):
                        return item
    except Exception:
        pass
    return None


def _clean_text(text: str) -> str:
    """Unescape and strip HTML text."""
    if not text:
        return text
    return html.unescape(text).strip()


def _html_to_text(html_str: str) -> str:
    """Convert HTML to plain text."""
    soup = BeautifulSoup(html_str, "html.parser")
    return soup.get_text("\n").strip()


def _to_abs_url(url: str) -> str:
    """Normalize relative and protocol-relative URLs to absolute URLs."""
    if not url:
        return ""
    return urljoin(BASE_URL + "/", url.strip())


def _is_event_image_url(url: str) -> bool:
    """Keep likely event imagery and skip decorative platform assets."""
    if not url:
        return False

    lower = url.lower()
    if "/_standards/" in lower or "/icons/" in lower:
        return False

    return any(marker in lower for marker in ("/fotos/", "/rubrikfoto/", "/uploads/", "/stage/"))


def _add_image_url(event: Event, raw_url: str):
    """Add a normalized image URL once if it looks like event media."""
    full_url = _to_abs_url(raw_url)
    if full_url and _is_event_image_url(full_url) and full_url not in event.image_urls:
        event.image_urls.append(full_url)


# ---------------------------------------------------------------------------
# Event detail extraction
# ---------------------------------------------------------------------------

def extract_event_detail(
    page,
    event_id: str,
    listing_genre: str = "",
    listing_title: str = "",
    listing_venue: str = "",
) -> Event | None:
    """Navigate to a detail page and extract all available event data."""
    url = f"{BASE_URL}/{event_id}"
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=15000)
        page.wait_for_timeout(1500)
    except PlaywrightTimeout:
        _log(f"  ⚠ Timeout loading {url}, skipping.", indent=1)
        return None
    except Exception as e:
        _log(f"  ⚠ Error loading {url}: {e}", indent=1)
        return None

    event = Event(
        id=event_id,
        url=url,
        ical_url=f"{BASE_URL}/ical/{event_id}.ics",
        scraped_at=datetime.now(timezone.utc).isoformat(),
    )

    # --- JSON-LD (most reliable source) ---
    ld = _extract_jsonld(page)
    if ld:
        event.title = ld.get("name")
        if ld.get("performer"):
            perf = ld["performer"]
            if isinstance(perf, dict):
                event.subtitle = perf.get("name")
            elif isinstance(perf, list) and perf:
                event.subtitle = perf[0].get("name") if isinstance(perf[0], dict) else str(perf[0])

        loc = ld.get("location", {})
        if isinstance(loc, dict):
            event.venue_info.venue_name = loc.get("name")
            addr = loc.get("address", {})
            if isinstance(addr, dict):
                event.venue_info.venue_city = addr.get("addressLocality")
                street = addr.get("streetAddress")
                if street:
                    event.venue_info.venue_address = street

        if ld.get("startDate"):
            try:
                dt = datetime.fromisoformat(ld["startDate"])
                event.date_info.date = dt.strftime("%Y-%m-%d")
                event.time_info.time_start = dt.strftime("%H:%M")
                event.date_info.raw_date_string = ld["startDate"]
            except Exception:
                pass

        offers = ld.get("offers", {})
        if isinstance(offers, dict) and offers.get("price"):
            try:
                price = float(offers["price"])
                event.pricing.price_type = "PAID" if price > 0 else "FREE"
                event.pricing.price_min = price
                event.pricing.price_max = price
            except (ValueError, TypeError):
                pass

    # --- Title from DOM (fallback) ---
    if not event.title:
        try:
            title_el = page.query_selector(".kurz-mitte h2")
            if title_el:
                raw = title_el.inner_text().strip()
                lines = [l.strip() for l in raw.split("\n") if l.strip()]
                if lines:
                    event.title = lines[0]
                    if len(lines) > 1:
                        event.subtitle = " – ".join(lines[1:])
        except Exception:
            pass

    if not event.title and listing_title:
        event.title = listing_title

    # --- Pretitle (series name) ---
    try:
        pretitel_el = page.query_selector(".pretitel")
        if pretitel_el:
            pretitel = pretitel_el.inner_text().strip()
            if pretitel and not event.subtitle:
                event.subtitle = pretitel
    except Exception:
        pass

    # --- Genre and category ---
    genre_text = listing_genre
    try:
        genre_el = page.query_selector(".genre")
        if genre_el:
            genre_text = genre_el.inner_text().strip()
    except Exception:
        pass

    event.category, event.genre = classify_category(genre_text)

    # --- Venue ---
    if not event.venue_info.venue_name:
        try:
            loc_el = page.query_selector("span.location, .kurz-mitte .location")
            if loc_el:
                loc_text = loc_el.inner_text().strip()
                event.venue_info.venue_name, event.venue_info.venue_city = parse_venue_location(loc_text)
        except Exception:
            pass

    if not event.venue_info.venue_name and listing_venue:
        event.venue_info.venue_name, event.venue_info.venue_city = parse_venue_location(listing_venue)

    # --- Date ---
    if not event.date_info.date:
        try:
            date_el = page.query_selector(".datum-veranstaltungen")
            if date_el:
                event.date_info.raw_date_string = date_el.inner_text().strip()
        except Exception:
            pass

    if not event.date_info.raw_date_string:
        try:
            body_text = page.inner_text("body")
            date_match = re.search(r"(\w{2},\s+\d{1,2}\.\s+\w+\s+\d{4})", body_text)
            if date_match:
                event.date_info.raw_date_string = date_match.group(1)
        except Exception:
            pass

    if event.date_info.raw_date_string and not event.date_info.date:
        start, end = parse_date_range(event.date_info.raw_date_string)
        if start:
            event.date_info.date_start = start
            event.date_info.date_end = end
            event.date_info.date = start
        else:
            event.date_info.date = parse_german_date(event.date_info.raw_date_string)

    if not event.date_info.date:
        event.date_info.date = datetime.now().strftime("%Y-%m-%d")

    # --- Time ---
    if not event.time_info.time_start:
        try:
            time_el = page.query_selector(".beginn, .uhrzeit, div.uhrzeit")
            if time_el:
                time_text = time_el.inner_text().strip()
                times = parse_time(time_text)
                event.time_info.time_start = times.get("time_start")
                event.time_info.time_end = times.get("time_end")
                event.time_info.time_doors = times.get("time_doors")
        except Exception:
            pass

    # --- Description ---
    try:
        desc_el = (
            page.query_selector(".lang-mitte .infos")
            or page.query_selector(".eventtext")
            or page.query_selector("div.infos")
        )
        if desc_el:
            event.description = _html_to_text(desc_el.inner_html())
        else:
            content = page.query_selector(".lang-mitte, #content, .content, main")
            if content:
                event.description = _html_to_text(content.inner_html())
    except Exception:
        pass

    # --- Date range from description ---
    if event.description:
        start, end = parse_date_range(event.description)
        if start:
            event.date_info.date_start = start
            event.date_info.date_end = end
            if not event.date_info.date:
                event.date_info.date = start

    # --- Images ---
    try:
        img_links = page.query_selector_all(
            "a.fancybox, a.thickbox, a[href*='/fotos/'], a[href*='/RubrikFoto/']"
        )
        for link in img_links:
            href = link.get_attribute("href")
            if href:
                _add_image_url(event, href)

        img_tags = page.query_selector_all(
            "img[src*='/fotos/'], img[src*='/RubrikFoto/'], "
            "img[data-src*='/fotos/'], img[data-src*='/RubrikFoto/']"
        )
        for img in img_tags:
            src = img.get_attribute("src") or img.get_attribute("data-src")
            if src:
                _add_image_url(event, src)

        og_img = page.query_selector("meta[property='og:image'], meta[name='og:image']")
        if og_img:
            content = og_img.get_attribute("content")
            if content:
                _add_image_url(event, content)

        if ld and ld.get("image"):
            ld_images = ld.get("image")
            if isinstance(ld_images, str):
                _add_image_url(event, ld_images)
            elif isinstance(ld_images, list):
                for img_url in ld_images:
                    if isinstance(img_url, str):
                        _add_image_url(event, img_url)
    except Exception as e:
        _log(f"  ⚠ Image extraction failed for {url}: {e}", indent=1)

    # --- Pricing ---
    if not event.pricing.price_type:
        try:
            body_text = page.inner_text("body")
            prices = parse_price(body_text)
            event.pricing.price_type = prices.get("price_type")
            event.pricing.price_min = prices.get("price_min")
            event.pricing.price_max = prices.get("price_max")
            event.pricing.price_note = prices.get("price_note")
        except Exception:
            pass

    # --- Sold out ---
    try:
        body_lower = page.inner_text("body").lower()
        if "ausverkauft" in body_lower or "ausgebucht" in body_lower:
            event.is_soldout = True
    except Exception:
        pass

    # Clean text fields
    if event.title:
        event.title = _clean_text(event.title)
    if event.subtitle:
        event.subtitle = _clean_text(event.subtitle)
    if event.description:
        event.description = _clean_text(event.description)

    return event


# ---------------------------------------------------------------------------
# Listing page extraction
# ---------------------------------------------------------------------------

def extract_event_ids(page) -> list[dict]:
    """Extract event IDs and metadata from the listing page."""
    events = []
    containers = page.query_selector_all(".kurz-rahmen")
    _log(f"  Found {len(containers)} .kurz-rahmen containers")

    for container in containers:
        mitte = container.query_selector(".kurz-mitte")
        event_id = None
        if mitte:
            mid = mitte.get_attribute("id") or ""
            if mid.startswith("kurz") and mid[4:].isdigit():
                event_id = mid[4:]

        if not event_id:
            link = container.query_selector("a[id^='e']")
            if link:
                eid = link.get_attribute("id") or ""
                if eid.startswith("e") and eid[1:].isdigit():
                    event_id = eid[1:]

        if not event_id:
            continue

        genre_hint = ""
        try:
            genre_el = container.query_selector(".genre")
            if genre_el:
                genre_hint = genre_el.inner_text().strip()
        except Exception:
            pass

        title_hint = ""
        try:
            h2 = container.query_selector("h2")
            if h2:
                raw = h2.inner_text().strip()
                lines = [l.strip() for l in raw.split("\n") if l.strip()]
                title_hint = lines[0] if lines else ""
        except Exception:
            pass

        venue_hint = ""
        try:
            loc_el = container.query_selector(".location")
            if loc_el:
                venue_hint = loc_el.inner_text().strip()
        except Exception:
            pass

        events.append({
            "id": event_id,
            "genre_hint": genre_hint,
            "title_hint": title_hint,
            "venue_hint": venue_hint,
        })

    # Fallback: collect from aufklapplink anchors
    links = page.query_selector_all("a.aufklapplink, a[id^='e']")
    existing_ids = {e["id"] for e in events}
    for link in links:
        eid = link.get_attribute("id") or ""
        if eid.startswith("e") and eid[1:].isdigit():
            event_id = eid[1:]
            if event_id not in existing_ids:
                events.append({
                    "id": event_id,
                    "genre_hint": "",
                    "title_hint": "",
                    "venue_hint": "",
                })
                existing_ids.add(event_id)

    # Deduplicate
    seen = set()
    unique = []
    for e in events:
        if e["id"] not in seen:
            seen.add(e["id"])
            unique.append(e)

    return unique


# ---------------------------------------------------------------------------
# Main scraping orchestrator
# ---------------------------------------------------------------------------

def scrape_events(output_dir: str, target_date: str = None, headed: bool = False):
    """Scrape events for a given date and write JSON output."""
    global _start_time
    _start_time = time.time()

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print(f"  remscheid-live.de Event Scraper")
    print(f"  Target Date: {target_date if target_date else 'Today'}")
    print(f"  Run Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Output: {output_path.resolve()}")
    print(f"  Mode:   {'headed' if headed else 'headless'}")
    print("=" * 70)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            locale="de-DE",
        )
        page = context.new_page()

        # Load listing page
        _log("🌐 Loading remscheid-live.de ...")
        page.goto(BASE_URL, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(3000)

        try:
            cookie_btn = page.query_selector(
                "button:has-text('Akzeptieren'), button:has-text('OK'), "
                "button:has-text('Einverstanden'), a:has-text('Akzeptieren')"
            )
            if cookie_btn:
                cookie_btn.click()
                page.wait_for_timeout(500)
                _log("  🍪 Accepted cookie banner")
        except Exception:
            pass

        # Select date if provided
        if target_date:
            _log(f"📅 Selecting date: {target_date} ...")
            try:
                page.locator("select#date").select_option(value=target_date)
                page.wait_for_timeout(3000)
            except Exception as e:
                _log(f"  ⚠ Could not select date: {e}")

        # Extract event IDs
        _log("📋 Extracting event IDs from listing page ...")
        event_stubs = extract_event_ids(page)
        _log(f"  Found {len(event_stubs)} events for {target_date if target_date else 'today'}")

        genres_found = {}
        for stub in event_stubs:
            g = stub.get("genre_hint") or "unknown"
            genres_found[g] = genres_found.get(g, 0) + 1
        _log("  Genre distribution from listing page:")
        for g, count in sorted(genres_found.items(), key=lambda x: -x[1]):
            _log(f"    {g}: {count}", indent=1)

        if not event_stubs:
            _log("⚠ No events found! The page structure may have changed.")
            browser.close()
            return

        # Scrape detail pages
        _log(f"🔍 Scraping {len(event_stubs)} detail pages ...")
        print("-" * 70)

        results = []
        errors = 0
        for i, stub in enumerate(event_stubs, 1):
            event = extract_event_detail(
                page, stub["id"],
                listing_genre=stub.get("genre_hint", ""),
                listing_title=stub.get("title_hint", ""),
                listing_venue=stub.get("venue_hint", ""),
            )
            if event:
                results.append(event)
                _log_event_summary(event, i, len(event_stubs))
            else:
                errors += 1
                _log(f"[{i}/{len(event_stubs)}] ✗ Event {stub['id']} — scrape failed")

            page.wait_for_timeout(800)

        browser.close()

    # Write output
    print("-" * 70)

    # Convert to raw and schema.org formats
    events_raw = [e.to_dict() for e in results]
    events_schema = [event_to_schema_org(e) for e in results]

    events_raw_file = output_path / "events.json"
    events_schema_file = output_path / "events.schema.json"

    with open(events_raw_file, "w", encoding="utf-8") as f:
        json.dump(events_raw, f, ensure_ascii=False, indent=2)

    with open(events_schema_file, "w", encoding="utf-8") as f:
        json.dump(events_schema, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(results)} raw events → {events_raw_file}")
    print(f"Saved {len(events_schema)} schema events → {events_schema_file}")

    # Collect stats
    categories = {}
    cities = set()
    for e in results:
        cat = e.category or "OTHER"
        categories[cat] = categories.get(cat, 0) + 1
        if e.venue_info.venue_city:
            cities.add(e.venue_info.venue_city)

    metadata = {
        "source_url": BASE_URL,
        "scrape_date": datetime.now().strftime("%Y-%m-%d"),
        "scrape_timestamp": datetime.now(timezone.utc).isoformat(),
        "method": "Python + Playwright (headless Chromium)",
        "total_events": len(results),
        "errors": errors,
        "categories": categories,
        "cities_covered": sorted(cities),
    }
    meta_file = output_path / "metadata.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    # Summary
    elapsed = time.time() - _start_time
    print()
    print("=" * 70)
    _log("📊 SCRAPING COMPLETE")
    print()
    _log(f"  Total events scraped:  {len(results)}")
    _log(f"  Failed:                {errors}")
    _log(f"  Duration:              {elapsed:.1f}s ({elapsed/len(event_stubs):.1f}s/event)")
    print()
    _log(f"  Categories:")
    for cat, count in sorted(categories.items(), key=lambda x: -x[1]):
        _log(f"    {cat:20s}  {count:3d}")
    print()
    _log(f"  Cities ({len(cities)}):")
    for city in sorted(cities):
        _log(f"    {city}")
    print()
    _log(f"  📁 Raw events:    {events_raw_file}")
    _log(f"  📁 Schema events: {events_schema_file}")
    _log(f"  📁 Metadata:      {meta_file}")
    print("=" * 70)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Scrape cultural events from remscheid-live.de"
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="Output directory (default: data/remscheid-live-YYYY-MM-DD/)",
    )
    parser.add_argument(
        "--date", "-d",
        default=None,
        help="Target date to scrape in YYYY.MM.DD or YYYY-MM-DD format (default: today's events)",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in headed (visible) mode for debugging",
    )
    args = parser.parse_args()

    target_date = args.date
    if target_date and "-" in target_date:
        target_date = target_date.replace("-", ".")

    if args.output:
        output_dir = args.output
    else:
        if target_date:
            folder_date = target_date.replace(".", "-")
        else:
            folder_date = datetime.now().strftime("%Y-%m-%d")
        output_dir = f"data/remscheid-live-{folder_date}"

    scrape_events(output_dir, target_date=target_date, headed=args.headed)


if __name__ == "__main__":
    main()
