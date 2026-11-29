from datetime import datetime

from scrapers.theatre.odeon import parse_events


def _performance(title: str, date: str, time: str = "19:30", **overrides) -> dict:
    performance = {
        "title": title,
        "date": date,
        "startTime": time,
        "status": "active",
        "isListed": True,
        "category": "Sala Studio",
        "venue": "Sala Majestic",
        "subtitle": "de Autor, regia Regizor",
        "ticketPrices": "60 lei Cat. I; 40 lei Cat. II",
        "detailsUrl": "https://teatrul-odeon.ro/spectacol/test/",
    }
    performance.update(overrides)
    return performance


def test_parses_dates_halls_prices_and_same_title_occurrences():
    data = {"performances": [
        _performance("Pescărușul", "2026-12-31", "18:00", category="", venue="Sala Majestic"),
        _performance("Pescărușul", "2026-10-02"),
        _performance("Vernisaj", "2026-10-03", "18:00", category="", venue=""),
    ]}
    events = parse_events(data, datetime(2026, 9, 27))
    assert [(event.title, event.date, event.venue) for event in events] == [
        ("Pescărușul", datetime(2026, 10, 2, 19, 30), "Teatrul Odeon - Sala Studio"),
        ("Vernisaj", datetime(2026, 10, 3, 18, 0), "Teatrul Odeon"),
        ("Pescărușul", datetime(2026, 12, 31, 18, 0), "Teatrul Odeon - Sala Majestic"),
    ]
    assert events[0].price == "60 lei Cat. I; 40 lei Cat. II"
    assert events[0].artist == "de Autor, regia Regizor"
    assert events[0].url == "https://teatrul-odeon.ro/spectacol/test/"


def test_skips_past_inactive_unlisted_duplicate_and_malformed_entries():
    future = _performance("Macbeth", "2026-10-03", "19:00")
    data = {"performances": [
        _performance("Old", "2025-12-31"),
        _performance("Cancelled", "2026-10-04", status="cancelled"),
        _performance("Hidden", "2026-10-05", isListed=False),
        _performance("Broken", "not-a-date"),
        future,
        future,
    ]}
    events = parse_events(data, datetime(2026, 9, 27))
    assert [(event.title, event.date) for event in events] == [
        ("Macbeth", datetime(2026, 10, 3, 19, 0))
    ]
