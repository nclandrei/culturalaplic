import json
import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

from models import Event
from services.http import fetch_page

BASE_URL = "https://www.rezervari.cuibulartistilor.ro"
EVENTS_URL = BASE_URL + "/program"
# JSON feed behind the official /program page.
OCCURRENCES_URL = "https://rezervari.cuibulartistilor.ro/api/events/list/occurences"
# The feed is the programme itself: an empty list means nothing is scheduled.
ALLOW_EMPTY_RESULTS = True
BUCHAREST = ZoneInfo("Europe/Bucharest")


def slugify(name: str) -> str:
    """Build the /spectacol/<slug> path the way the official site does."""
    ascii_name = unicodedata.normalize("NFD", name.lower())
    ascii_name = "".join(c for c in ascii_name if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")


def parse_timestamp(value: object) -> datetime | None:
    """Parse an API date (epoch milliseconds or ISO string) as Bucharest local time."""
    try:
        if isinstance(value, (int, float)):
            moment = datetime.fromtimestamp(value / 1000, BUCHAREST)
        else:
            moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            moment = moment.astimezone(BUCHAREST) if moment.tzinfo else moment
    except (TypeError, ValueError, OverflowError):
        return None
    return moment.replace(tzinfo=None)


def parse_occurrence(item: dict, now: datetime) -> Event | None:
    """Parse one listed performance from the occurrences feed."""
    title = (item.get("occurenceName") or item.get("eventName") or "").strip()
    event_date = parse_timestamp(item.get("occurenceStartDate"))
    if not title or not event_date:
        return None

    listing_start = parse_timestamp(item.get("occurenceListingStartDateWeb"))
    if listing_start and listing_start > now:
        return None  # The site hides occurrences until their listing starts.

    venue = (
        item.get("locationOccurenceLabel")
        or item.get("occurenceLocationLabel")
        or "Cuibul Artiștilor"
    ).strip()

    return Event(
        title=title,
        artist=None,
        venue=venue,
        date=event_date,
        url=f"{BASE_URL}/spectacol/{slugify(title)}",
        source="cuibul",
        category="theatre",
        price=None,
    )


def scrape() -> list[Event]:
    """Fetch upcoming events from Cuibul Artistilor."""
    payload = json.loads(fetch_page(OCCURRENCES_URL))
    occurrences = payload.get("result") if isinstance(payload, dict) else None
    if not isinstance(occurrences, list):
        raise ValueError("Cuibul Artistilor occurrences feed has no result list")

    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    events: list[Event] = []
    seen: set[tuple[str, str]] = set()
    for item in occurrences:
        event = parse_occurrence(item, now) if isinstance(item, dict) else None
        if event and event.date >= today:
            key = (event.title, event.date.isoformat())
            if key not in seen:
                seen.add(key)
                events.append(event)

    events.sort(key=lambda e: e.date)
    return events
