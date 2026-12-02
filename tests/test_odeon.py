from datetime import datetime

from scrapers.theatre import odeon
from scrapers.theatre.odeon import parse_shows


def _show(name: str, *dates: str, room: str = "Sala Studio", author: str = " De Will  Eno ") -> dict:
    return {
        "name": name,
        "author": author,
        "detailsUrl": "https://teatrul-odeon.ro/spectacol/test/",
        "rooms": [
            {"name": room, "representations": [{"date": date} for date in dates]}
        ],
    }


def test_emits_one_event_per_performance_with_hall_and_author():
    events = parse_shows(
        [
            _show("Cabaret", "2026-12-10T19:00:00", "2026-12-09T19:00:00", room="Sala Majestic"),
            _show("Delirium", "2026-12-04T19:30:00", author=""),
        ],
        datetime(2026, 12, 2, 12, 0),
    )
    assert [(event.title, event.date, event.venue) for event in events] == [
        ("Delirium", datetime(2026, 12, 4, 19, 30), "Teatrul Odeon - Sala Studio"),
        ("Cabaret", datetime(2026, 12, 9, 19, 0), "Teatrul Odeon - Sala Majestic"),
        ("Cabaret", datetime(2026, 12, 10, 19, 0), "Teatrul Odeon - Sala Majestic"),
    ]
    assert events[0].artist is None
    assert events[1].artist == "De Will Eno"
    assert events[1].url == "https://teatrul-odeon.ro/spectacol/test/"


def test_skips_past_duplicate_and_malformed_performances():
    show = _show("Macbeth", "2026-12-01T19:00:00", "not-a-date", "2026-12-02T19:00:00")
    events = parse_shows([show, show], datetime(2026, 12, 2, 20, 0))
    assert [(event.title, event.date) for event in events] == [
        ("Macbeth", datetime(2026, 12, 2, 19, 0))
    ]


def test_scrape_sends_token_from_app_bundle(monkeypatch):
    requests = []

    def fake_fetch_page(url, **kwargs):
        requests.append((url, kwargs))
        if url == odeon.TICKETS_URL:
            return '<script defer="defer" src="/static/js/main.abc123.js"></script>'
        if url.endswith("main.abc123.js"):
            return 'e.headers.T="73b5407e-d8ef-4c3a-9a59-f15430386000",e.headers.S=x'
        return '[{"name": "Ludwig", "rooms": [{"name": "Sala Studio", "representations": [{"date": "2099-01-01T19:30:00"}]}]}]'

    monkeypatch.setattr(odeon, "fetch_page", fake_fetch_page)
    events = odeon.scrape()

    assert requests[-1] == (
        odeon.SHOWS_API_URL,
        {"headers": {"T": "73b5407e-d8ef-4c3a-9a59-f15430386000"}},
    )
    assert [(event.title, event.date) for event in events] == [
        ("Ludwig", datetime(2099, 1, 1, 19, 30))
    ]
