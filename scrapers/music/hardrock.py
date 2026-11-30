import re
from datetime import datetime, time

from bs4 import BeautifulSoup

from models import Event
from services.http import fetch_page

BASE_URL = "https://cafe.hardrock.com/bucharest"
EVENTS_URL = f"{BASE_URL}/event-calendar.aspx"
MAX_PAGES = 5
MONTHS_AHEAD = 2
LIVE_TITLE_PATTERN = re.compile(r"\b(?:live|concert)\b", re.IGNORECASE)


def extract_artist_from_title(title: str) -> str | None:
    """Extract artist name from event title."""
    title = re.sub(r"^SOLD\s*OUT\s*[-–]\s*", "", title, flags=re.IGNORECASE)
    title = title.split("|", 1)[0].strip()
    title = re.sub(r"\s*(Live\s*)?Concert\s*$", "", title, flags=re.IGNORECASE)
    
    separators = [" - ", " – ", " | ", " @ ", ": "]
    for sep in separators:
        if sep in title:
            return title.split(sep)[0].strip()
    return title


def parse_date(event_div: BeautifulSoup) -> datetime | None:
    """Parse date from event card's h3 data attributes."""
    date_elem = event_div.select_one("h3.calListDay")
    if not date_elem:
        return None
    
    year = date_elem.get("data-date-year-number")
    month = date_elem.get("data-date-month-number")
    day = date_elem.get("data-date-day-number")
    
    if year and month and day:
        try:
            return datetime(int(year), int(month), int(day))
        except ValueError:
            pass
    
    return None


def parse_price(event_div: BeautifulSoup) -> str | None:
    """Extract price from event description."""
    desc_elem = event_div.select_one(".calListDayEventDescription")
    if not desc_elem:
        return None
    
    desc_text = desc_elem.get_text(strip=True)
    
    if "free" in desc_text.lower():
        return "Gratis"
    
    price_match = re.search(r"(\d+)\s*lei", desc_text, re.IGNORECASE)
    if price_match:
        return f"from {price_match.group(1)} lei"
    
    if "donation" in desc_text.lower():
        return desc_text
    
    return None


def parse_start_time(event_div: BeautifulSoup) -> time | None:
    """Parse the advertised start time embedded in an event card."""
    time_elem = event_div.select_one(".calListDayEventTime")
    if not time_elem:
        return None

    match = re.search(
        r"\b\d{1,2}:\d{2}\s*(?:AM|PM)\b",
        time_elem.get_text(" ", strip=True),
        re.IGNORECASE,
    )
    if not match:
        return None

    try:
        return datetime.strptime(match.group(0).upper(), "%I:%M %p").time()
    except ValueError:
        return None


def parse_event(event_div: BeautifulSoup) -> Event | None:
    """Parse a single event from HTML."""
    category_elem = event_div.select_one(".calListDayEventCategory")
    category_text = category_elem.get_text(strip=True) if category_elem else ""
    title_elem = event_div.select_one(".calListDayEventTitle")
    if not title_elem:
        return None
    
    title = title_elem.get_text(strip=True)
    # Concerts are filed under "Live Events" or, for headline shows, "Special Events".
    is_live = category_text.lower() == "live events" or (
        category_text.lower() == "special events" and LIVE_TITLE_PATTERN.search(title)
    )
    if not is_live:
        return None
    
    link_elem = event_div.select_one("a.calListDayEventLink")
    if not link_elem:
        return None
    
    href = link_elem.get("href", "")
    url = EVENTS_URL + href if href.startswith("?") else href
    
    event_date = parse_date(event_div)
    if not event_date:
        return None
    start_time = parse_start_time(event_div)
    if start_time:
        event_date = datetime.combine(event_date.date(), start_time)
    
    artist = extract_artist_from_title(title)
    price = parse_price(event_div)
    
    return Event(
        title=title,
        artist=artist,
        venue="Hard Rock Cafe Bucharest",
        date=event_date,
        url=url,
        source="hardrock",
        category="music",
        price=price,
    )


def scrape_page(url: str = EVENTS_URL) -> tuple[list[Event], str | None]:
    """Scrape one listing page. Returns its events and the next page URL, if any."""
    try:
        html = fetch_page(url, needs_js=True)
    except Exception as e:
        print(f"Failed to fetch Hard Rock Cafe page {url}: {e}")
        return [], None
    
    soup = BeautifulSoup(html, "html.parser")
    events: list[Event] = []
    
    for event_div in soup.select(".calListDayEvent"):
        event = parse_event(event_div)
        if event:
            events.append(event)
    
    next_page_link = soup.select_one(".calPagingNextPage a[href]")
    next_url = EVENTS_URL + next_page_link["href"] if next_page_link else None
    
    return events, next_url


def scrape() -> list[Event]:
    """Fetch upcoming events from Hard Rock Cafe Bucharest."""
    events: list[Event] = []
    seen_urls: set[str] = set()
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # The calendar lists one month at a time, so month-end runs need the next month too.
    for offset in range(MONTHS_AHEAD):
        year, month = divmod(today.month - 1 + offset, 12)
        url: str | None = f"{EVENTS_URL}?date={month + 1}/1/{today.year + year}&display=list"
        for _ in range(MAX_PAGES):
            if not url:
                break
            page_events, url = scrape_page(url)
            for event in page_events:
                if event.date >= today and event.url not in seen_urls:
                    seen_urls.add(event.url)
                    events.append(event)
    
    events.sort(key=lambda e: e.date)
    
    return events
