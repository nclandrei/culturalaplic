import re
from datetime import datetime

from models import Event
from services.http import fetch_page

BASE_URL = "https://festivalenescu.ro"
FESTIVAL_EVENTS_URL = f"{BASE_URL}/ro/festivalul-george-enescu/concerte"
COMPETITION_EVENTS_URL = (
    f"{BASE_URL}/ro/concursul-international-george-enescu/evenimente"
)
EVENTS_URL = COMPETITION_EVENTS_URL
EVENTS_URLS = (FESTIVAL_EVENTS_URL, COMPETITION_EVENTS_URL)
ALLOW_EMPTY_RESULTS = True  # An accessible, completed festival has no future shows.
READER_BASE_URL = "https://r.jina.ai/"
# Cloudflare challenges the reader's HTML output, but a fresh full-page Markdown
# conversion of the official listing gets through. The reader's cache can hold
# a stale challenge page, so bypass it.
READER_HEADERS = {"X-Respond-With": "markdown", "X-No-Cache": "true"}
CHALLENGE_ATTEMPTS = 3

ROMANIAN_MONTHS = {
    "ianuarie": 1, "februarie": 2, "martie": 3, "aprilie": 4,
    "mai": 5, "iunie": 6, "iulie": 7, "august": 8,
    "septembrie": 9, "octombrie": 10, "noiembrie": 11, "decembrie": 12,
}
DATE_LINE = re.compile(r"\w+\s+(\d{1,2})\s+(\w+)\s+(\d{4})")
TIME_LINE = re.compile(r"(\d{1,2})[:.](\d{2})")
EVENT_HEADING = re.compile(r"##\s+\[(.+)\]\((\S+?)(?:\s+\"[^\"]*\")?\)")
PROGRAMME_HEADING = re.compile(r"#+\s.*\bprogram", re.IGNORECASE)


def reader_url(url: str) -> str:
    """Route the official page through a CI-accessible HTML reader."""
    return f"{READER_BASE_URL}{url}"


def parse_date_line(line: str) -> datetime | None:
    """Parse a listing date line such as 'Duminică 23 August 2026'."""
    match = DATE_LINE.fullmatch(line)
    if not match:
        return None
    month = ROMANIAN_MONTHS.get(match.group(2).lower())
    if not month:
        return None
    try:
        return datetime(int(match.group(3)), month, int(match.group(1)))
    except ValueError:
        return None


def parse_event(date: datetime, details: list[str], heading: re.Match) -> Event:
    """Build an event from a listing date, the lines under it, and its title link."""
    hour, minute = 19, 0
    places: list[str] = []
    for line in details:
        time_match = TIME_LINE.fullmatch(line)
        if time_match and not places:
            hour, minute = int(time_match.group(1)), int(time_match.group(2))
        elif not time_match:
            places.append(line)

    venue = places[0] if places else "Festivalul George Enescu"
    if len(places) > 1 and places[1] != "București":
        venue = f"{venue}, {places[1]}"

    return Event(
        title=" ".join(heading.group(1).split()),
        artist=None,
        venue=venue,
        date=date.replace(hour=hour, minute=minute),
        url=heading.group(2),
        source="Festivalul Enescu",
        category="music",
        price=None,
    )


def parse_listing(markdown: str) -> list[Event]:
    """Parse the reader's Markdown of an official programme listing.

    Each event is a date line, optional time, venue, city and labels, followed
    by a ``## [title](url)`` heading.
    """
    events: list[Event] = []
    date: datetime | None = None
    details: list[str] = []
    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        line_date = parse_date_line(line)
        if line_date:
            date, details = line_date, []
            continue
        heading = EVENT_HEADING.fullmatch(line)
        if heading and date:
            events.append(parse_event(date, details, heading))
            date = None
        elif date:
            details.append(line)
    return events


def scrape() -> list[Event]:
    """Fetch Festival and International Competition events."""
    events: list[Event] = []
    seen: set[tuple[str, str]] = set()
    valid_listings = 0
    blocked_listings: list[str] = []
    today = datetime.now().date()

    for events_url in EVENTS_URLS:
        # Cloudflare lets most, but not all, fresh reader fetches through.
        for _ in range(CHALLENGE_ATTEMPTS):
            try:
                markdown = fetch_page(
                    reader_url(events_url),
                    needs_js=False,
                    timeout=30000,
                    headers=READER_HEADERS,
                )
            except Exception as e:
                print(f"Failed to fetch Festivalul Enescu events from {events_url}: {e}")
                markdown = None
                break
            title_match = re.search(r"^Title:\s*(.*)$", markdown, re.MULTILINE)
            title = title_match.group(1).casefold() if title_match else ""
            if "just a moment" not in title and "attention required" not in title:
                break
        else:
            blocked_listings.append(events_url)
            continue
        if markdown is None:
            continue

        listing = parse_listing(markdown)
        if listing or PROGRAMME_HEADING.search(markdown):
            valid_listings += 1
        for event in listing:
            if event.date.date() >= today:
                key = (event.title, event.date.isoformat())
                if key not in seen:
                    seen.add(key)
                    events.append(event)

    if blocked_listings:
        raise ValueError(f"Festivalul Enescu programme blocked: {', '.join(blocked_listings)}")
    if not valid_listings:
        raise ValueError("Festivalul Enescu returned no verifiable programme markup")
    events.sort(key=lambda e: e.date)
    return events
