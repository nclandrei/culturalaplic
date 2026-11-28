import re
from datetime import datetime
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from models import Event
from services.http import fetch_page

BASE_URL = "https://expirat.iabilet.ro"
SCHEDULE_URL = f"{BASE_URL}/"
MIN_EXPECTED_EVENTS = 1

ROMANIAN_MONTHS = {
    "ianuarie": 1, "februarie": 2, "martie": 3, "aprilie": 4,
    "mai": 5, "iunie": 6, "iulie": 7, "august": 8,
    "septembrie": 9, "octombrie": 10, "noiembrie": 11, "decembrie": 12,
}
# e.g. "marți, 1 decembrie, ora 20:45" or "miercuri, 3 februarie '27"
DATE_PATTERN = re.compile(
    r"(\d{1,2})\s+([a-zăâîșț]+)(?:\s+'(\d{2}))?(?:,\s*ora\s+(\d{1,2}):(\d{2}))?",
    re.IGNORECASE,
)


def extract_artist_from_title(title: str) -> str | None:
    """Extract artist name from event title."""
    title = re.sub(r"^SOLD\s*OUT\s*[•·\-–]\s*", "", title, flags=re.I).strip()
    
    separators = [" • ", " · ", " - ", " – ", " | "]
    for sep in separators:
        if sep in title:
            return title.split(sep)[0].strip()
    return title


def parse_card_date(text: str, today: datetime) -> datetime | None:
    """Parse an iaBilet card date; the year is shown only outside the current year."""
    match = DATE_PATTERN.search(text)
    if not match:
        return None
    month = ROMANIAN_MONTHS.get(match.group(2).lower())
    if not month:
        return None
    day = int(match.group(1))
    hour = int(match.group(4)) if match.group(4) else 0
    minute = int(match.group(5)) if match.group(5) else 0
    try:
        if match.group(3):
            return datetime(2000 + int(match.group(3)), month, day, hour, minute)
        event_date = datetime(today.year, month, day, hour, minute)
        if event_date.date() < today.date():
            event_date = event_date.replace(year=today.year + 1)
        return event_date
    except ValueError:
        return None


def parse_card(card: Tag, today: datetime) -> Event | None:
    """Parse one iaBilet event card from the Expirat schedule."""
    link = card.select_one(".desc a[href]")
    title_elem = card.select_one(".desc h1")
    lines = card.select(".date-location p")
    if not link or not title_elem or len(lines) < 2:
        return None

    title = title_elem.get_text(" ", strip=True)
    event_date = parse_card_date(lines[1].get_text(" ", strip=True), today)
    if not title or not event_date:
        return None

    venue = lines[0].get_text(" ", strip=True).split(",", 1)[0] or "Expirat"
    url = urljoin(BASE_URL, urlparse(link["href"]).path)

    return Event(
        title=title,
        artist=extract_artist_from_title(title),
        venue=venue,
        date=event_date,
        url=url,
        source="expirat",
        category="music",
        price=None,
    )


def scrape() -> list[Event]:
    """Fetch upcoming events from Expirat."""
    events: list[Event] = []
    seen_urls: set[str] = set()
    
    try:
        html = fetch_page(SCHEDULE_URL, needs_js=False)
    except Exception as e:
        print(f"Failed to fetch Expirat schedule: {e}")
        return events
    
    soup = BeautifulSoup(html, "html.parser")
    today = datetime.now()

    for card in soup.select('[data-event-list="item"]'):
        event = parse_card(card, today)
        if event and event.url not in seen_urls:
            seen_urls.add(event.url)
            events.append(event)

    events.sort(key=lambda event: event.date)
    return events
