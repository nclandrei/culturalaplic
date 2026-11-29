import json
import re
from datetime import datetime
from html import unescape

from models import Event
from services.http import fetch_page

BASE_URL = "https://teatrul-odeon.ro"
EVENTS_URL = f"{BASE_URL}/programul-teatrului-odeon-pe-zile/"
WIDGET_HEADERS = {"Referer": EVENTS_URL}


def _hall(performance: dict) -> str | None:
    """Return the hall shown on the program card (category first, as the widget does)."""
    for key in ("category", "venue"):
        value = str(performance.get(key) or "").strip()
        if value.lower().startswith("sala "):
            return value
    return None


def _parse_performance(performance: dict, today: datetime) -> Event | None:
    if performance.get("status") != "active" or performance.get("isListed") is False:
        return None

    title = str(performance.get("title") or "").strip()
    try:
        event_date = datetime.strptime(
            f"{performance.get('date')} {performance.get('startTime')}",
            "%Y-%m-%d %H:%M",
        )
    except ValueError:
        return None
    if not title or event_date < today:
        return None

    hall = _hall(performance)
    return Event(
        title=title,
        artist=str(performance.get("subtitle") or "").strip() or None,
        venue=f"Teatrul Odeon - {hall}" if hall else "Teatrul Odeon",
        date=event_date,
        url=performance.get("detailsUrl") or performance.get("ticketUrl") or EVENTS_URL,
        source="odeon",
        category="theatre",
        price=str(performance.get("ticketPrices") or "").strip() or None,
    )


def parse_events(data: dict, now: datetime | None = None) -> list[Event]:
    """Parse the program widget feed, which carries explicit ISO dates."""
    today = (now or datetime.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    events: list[Event] = []
    seen: set[tuple[str, datetime]] = set()
    for performance in data.get("performances") or []:
        event = _parse_performance(performance, today)
        if event and (event.title, event.date) not in seen:
            seen.add((event.title, event.date))
            events.append(event)
    return sorted(events, key=lambda event: event.date)


def scrape() -> list[Event]:
    """Fetch upcoming performances from Teatrul Odeon's official program widget."""
    page = fetch_page(EVENTS_URL)
    script_match = re.search(r'src="([^"]+/hub/api/embed/program\.js\?[^"]+)"', page)
    if not script_match:
        raise ValueError("Teatrul Odeon program widget script not found")
    script = fetch_page(unescape(script_match.group(1)), headers=WIDGET_HEADERS)
    data_match = re.search(r'DATA_URL\s*=\s*"([^"]+)"', script)
    if not data_match:
        raise ValueError("Teatrul Odeon program widget data URL not found")
    data = json.loads(fetch_page(data_match.group(1), headers=WIDGET_HEADERS))
    if not data.get("success"):
        raise ValueError(f"Teatrul Odeon program widget error: {data.get('error')}")
    return parse_events(data)
