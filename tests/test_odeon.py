from datetime import datetime

from scrapers.theatre.odeon import parse_events


def _row(title: str, start: str, status: str = "EventScheduled", hall: str = "Sala Studio") -> str:
    return f'''<div class="eventon_list_event scheduled">
      <div class="evo_event_schema"><a itemprop="url" href="/events/wrong-calendar-url"></a>
      <meta itemprop="startDate" content="{start}+0:00"><meta itemprop="eventStatus" content="https://schema.org/{status}"></div>
      <span class="evcal_event_title">{title}</span>
      <span class="evcal_event_subtitle">de Autor, regia Regizor | În cadrul unui festival</span>
      <em class="event_location_name">{hall}, Preț bilete: 60 lei Cat. I; 40 lei Cat. II.</em>
      <a class="evo_cusmeta_btn" href="/spectacol/test/">Detalii</a>
    </div>'''


def test_parses_explicit_dates_halls_prices_and_same_title_occurrences():
    html = _row("Pescărușul | 14 +", "2026-10-2T19:30") + _row(
        "Pescărușul | 14 +", "2026-12-31T18:00", hall="Sala Majestic"
    )
    events = parse_events(html, datetime(2026, 9, 27))
    assert [(event.title, event.date) for event in events] == [
        ("Pescărușul", datetime(2026, 10, 2, 19, 30)),
        ("Pescărușul", datetime(2026, 12, 31, 18, 0)),
    ]
    assert events[0].venue == "Teatrul Odeon - Sala Studio"
    assert events[0].price == "60 lei Cat. I; 40 lei Cat. II"
    assert events[0].artist == "de Autor, regia Regizor"
    assert events[0].url == "https://teatrul-odeon.ro/spectacol/test/"


def test_skips_past_cancelled_duplicate_and_malformed_entries_without_rollover():
    future = _row("Macbeth | 14 +", "2026-10-3T19:00")
    html = (
        _row("Old", "2025-12-31T19:00")
        + _row("Cancelled", "2026-10-4T19:00", "EventCancelled")
        + _row("Broken", "not-a-date") + future + future
    )
    events = parse_events(html, datetime(2026, 9, 27))
    assert [(event.title, event.date) for event in events] == [
        ("Macbeth", datetime(2026, 10, 3, 19, 0))
    ]


def test_ticket_shop_shows_become_events_per_hall_and_representation():
    from scrapers.theatre.odeon import parse_ticket_shows

    shows = [{
        "name": "Cabaret",
        "author": " De Joe Masteroff ",
        "detailsUrl": "https://teatrul-odeon.ro/spectacol/cabaret",
        "rooms": [{
            "name": "Sala Majestic",
            "representations": [
                {"date": "2026-11-29T19:00:00"},
                {"date": "2026-12-09T19:00:00"},
                {"date": "2026-12-10T19:30:00"},
            ],
        }],
    }]
    events = parse_ticket_shows(shows, datetime(2026, 11, 30))
    assert [(e.title, e.date, e.venue, e.artist) for e in events] == [
        ("Cabaret", datetime(2026, 12, 9, 19, 0), "Teatrul Odeon - Sala Majestic", "Joe Masteroff"),
        ("Cabaret", datetime(2026, 12, 10, 19, 30), "Teatrul Odeon - Sala Majestic", "Joe Masteroff"),
    ]
    assert events[0].url == "https://teatrul-odeon.ro/spectacol/cabaret"
