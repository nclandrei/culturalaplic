import json
from datetime import datetime

from scrapers.theatre import odeon
from scrapers.theatre.odeon import parse_performances


def _perf(title: str, date: str, start: str = "19:00", **extra) -> dict:
    return {
        "title": title,
        "date": date,
        "startTime": start,
        "venue": "Sala Studio",
        "status": "active",
        "isListed": True,
        "subtitle": "de Autor, regia Regizor",
        "ticketPrices": "60 lei Cat. I; 40 lei Cat. II",
        "detailsUrl": "https://teatrul-odeon.ro/spectacol/test/",
        **extra,
    }


def _script(performances: list[dict]) -> str:
    return (
        "(function() {\n"
        '  const TENANT_ID = "tenant-teatrul-odeon";\n'
        f"  let PERFORMANCES = {json.dumps(performances, ensure_ascii=False)};\n"
        "  const TRACK = [1];\n"
        "})();"
    )


def test_parses_widget_dates_halls_prices_and_same_title_occurrences():
    script = _script([
        _perf("Pescărușul", "2026-12-31", "18:00", venue="Sala Majestic"),
        _perf("Pescărușul", "2026-10-02", "19:30"),
    ])
    events = parse_performances(script, datetime(2026, 9, 27))
    assert [(event.title, event.date) for event in events] == [
        ("Pescărușul", datetime(2026, 10, 2, 19, 30)),
        ("Pescărușul", datetime(2026, 12, 31, 18, 0)),
    ]
    assert events[0].venue == "Teatrul Odeon - Sala Studio"
    assert events[1].venue == "Teatrul Odeon - Sala Majestic"
    assert events[0].price == "60 lei Cat. I; 40 lei Cat. II"
    assert events[0].artist == "de Autor, regia Regizor"
    assert events[0].url == "https://teatrul-odeon.ro/spectacol/test/"


def test_skips_past_cancelled_suspended_unlisted_duplicate_and_malformed_entries():
    future = _perf("Macbeth", "2026-10-03")
    script = _script([
        _perf("Old", "2025-12-31"),
        _perf("Cancelled", "2026-10-04", status="cancelled"),
        _perf("Suspended", "2026-10-05", status="suspended"),
        _perf("Hidden", "2026-10-06", isListed=False),
        _perf("Broken", "not-a-date"),
        future,
        future,
    ])
    events = parse_performances(script, datetime(2026, 9, 27))
    assert [(event.title, event.date) for event in events] == [
        ("Macbeth", datetime(2026, 10, 3, 19, 0))
    ]


def test_scrape_loads_the_widget_script_embedded_in_the_programme_page(monkeypatch):
    widget_url = (
        "https://projects.doimih.net/hub/api/embed/program.js"
        "?tenant=tenant-teatrul-odeon&api_key=public"
    )
    page = f'<div id="program-spectacole-container"></div><script src="{widget_url}"></script>'
    requests = []

    def fake_fetch_page(url, **kwargs):
        requests.append((url, kwargs))
        return page if url == odeon.EVENTS_URL else _script([_perf("Macbeth", "2099-01-01")])

    monkeypatch.setattr(odeon, "fetch_page", fake_fetch_page)

    events = odeon.scrape()

    assert [event.title for event in events] == ["Macbeth"]
    assert requests[1] == (widget_url, {"headers": {"Referer": odeon.EVENTS_URL}})
