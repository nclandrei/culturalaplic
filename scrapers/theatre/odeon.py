import json
import re
from datetime import datetime
from urllib.parse import urljoin

from models import Event
from services.http import fetch_page

BASE_URL = "https://teatrul-odeon.ro"
EVENTS_URL = f"{BASE_URL}/programul-teatrului-odeon-pe-zile/"
TICKETS_URL = "https://bilete.teatrul-odeon.ro/"
SHOWS_API_URL = f"{TICKETS_URL}api/shop/shows"


def fetch_api_token() -> str:
    """Read the public client token the official ticketing app sends as header ``T``."""
    index = fetch_page(TICKETS_URL)
    bundle = re.search(r'src="(/static/js/main\.[^"]+\.js)"', index)
    if not bundle:
        raise ValueError("Teatrul Odeon ticketing app bundle not found")
    script = fetch_page(urljoin(TICKETS_URL, bundle.group(1)))
    token = re.search(r'headers\.T="([0-9a-f-]{36})"', script)
    if not token:
        raise ValueError("Teatrul Odeon ticketing API token not found")
    return token.group(1)


def parse_shows(shows: list[dict], now: datetime | None = None) -> list[Event]:
    """Turn the ticketing API's shows into one event per dated performance."""
    today = (now or datetime.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    events: list[Event] = []
    seen: set[tuple[str, datetime]] = set()
    for show in shows:
        title = " ".join(str(show.get("name") or "").split())
        if not title:
            continue
        artist = " ".join(str(show.get("author") or "").split()) or None
        url = show.get("detailsUrl") or EVENTS_URL
        for room in show.get("rooms") or []:
            hall = " ".join(str(room.get("name") or "").split())
            venue = f"Teatrul Odeon - {hall}" if hall else "Teatrul Odeon"
            for representation in room.get("representations") or []:
                try:
                    event_date = datetime.fromisoformat(str(representation.get("date")))
                except ValueError:
                    continue
                event_date = event_date.replace(tzinfo=None)
                if event_date < today or (title, event_date) in seen:
                    continue
                seen.add((title, event_date))
                events.append(
                    Event(title, artist, venue, event_date, url, "odeon", "theatre", None)
                )
    return sorted(events, key=lambda event: event.date)


def scrape() -> list[Event]:
    """Fetch upcoming performances from Teatrul Odeon's official ticketing app."""
    shows = json.loads(fetch_page(SHOWS_API_URL, headers={"T": fetch_api_token()}))
    return parse_shows(shows)
