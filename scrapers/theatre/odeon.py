import json
import re
from datetime import datetime

from bs4 import BeautifulSoup

from models import Event
from services.http import fetch_page

BASE_URL = "https://teatrul-odeon.ro"
EVENTS_URL = f"{BASE_URL}/programul-teatrului-odeon-pe-zile/"
WIDGET_SCRIPT_PATTERN = re.compile(r"/api/embed/program\.js")
PERFORMANCES_PATTERN = re.compile(r"\bPERFORMANCES\s*=\s*(\[.*?\]);\s*$", re.S | re.M)


def parse_performances(script: str, now: datetime | None = None) -> list[Event]:
    """Parse the performance list embedded in Odeon's programme widget script."""
    match = PERFORMANCES_PATTERN.search(script)
    if not match:
        raise ValueError("Odeon programme widget has no PERFORMANCES data")
    performances = json.loads(match.group(1))

    today = (now or datetime.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    events: list[Event] = []
    seen: set[tuple[str, datetime]] = set()
    for item in performances:
        if item.get("status") in ("cancelled", "suspended") or item.get("isListed") is False:
            continue
        title = (item.get("title") or "").strip()
        try:
            event_date = datetime.fromisoformat(
                f"{item.get('date')}T{item.get('startTime') or '00:00'}"
            )
        except (TypeError, ValueError):
            continue
        if not title or event_date < today or (title, event_date) in seen:
            continue
        seen.add((title, event_date))

        hall = (item.get("venue") or "").strip()
        subtitle = (item.get("subtitle") or "").split("|", 1)[0].strip()
        events.append(Event(
            title=title,
            artist=subtitle or None,
            venue=f"Teatrul Odeon - {hall}" if hall else "Teatrul Odeon",
            date=event_date,
            url=item.get("detailsUrl") or item.get("ticketUrl") or EVENTS_URL,
            source="odeon",
            category="theatre",
            price=(item.get("ticketPrices") or "").strip() or None,
        ))
    return sorted(events, key=lambda event: event.date)


def scrape() -> list[Event]:
    """Fetch upcoming performances from Teatrul Odeon's official programme widget."""
    soup = BeautifulSoup(fetch_page(EVENTS_URL), "html.parser")
    widget = soup.find("script", src=WIDGET_SCRIPT_PATTERN)
    if not widget:
        raise ValueError("Odeon programme widget script not found")
    # The widget's API key is only accepted when requested from Odeon's site.
    script = fetch_page(widget["src"], headers={"Referer": EVENTS_URL})
    return parse_performances(script)
