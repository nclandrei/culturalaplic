from unittest.mock import call, patch

import pytest

from scrapers.music import enescu


def test_scrape_includes_international_competition_events():
    competition_markdown = """Title: Evenimente

URL Source: https://festivalenescu.ro/ro/concursul-international-george-enescu/evenimente

Markdown Content:
# Concursul Internațional George Enescu, ediția a XX-a

 Programul evenimentelor

Duminică 23 August 2027

 19.00

 Ateneul Român

București

## [Concertul de deschidere al Concursului Internațional George Enescu](https://festivalenescu.ro/ro/concursul-international-george-enescu/evenimente/deschidere)

**ORCHESTRA NAȚIONALĂ RADIO**

[Detalii](https://festivalenescu.ro/ro/concursul-international-george-enescu/evenimente/deschidere)

Luni 24 August 2027

 Forumul German – Sala Oglinzilor

Sibiu

Concursul Enescu în țară

 10:00

## [Recital la Sibiu](https://festivalenescu.ro/ro/concursul-international-george-enescu/evenimente/sibiu)
"""

    with patch.object(
        enescu, "fetch_page", side_effect=["", competition_markdown]
    ) as fetch:
        events = enescu.scrape()

    assert fetch.call_args_list == [
        call(
            enescu.reader_url(enescu.FESTIVAL_EVENTS_URL),
            needs_js=False,
            timeout=30000,
            headers={"X-Respond-With": "markdown", "X-No-Cache": "true"},
        ),
        call(
            enescu.reader_url(enescu.COMPETITION_EVENTS_URL),
            needs_js=False,
            timeout=30000,
            headers={"X-Respond-With": "markdown", "X-No-Cache": "true"},
        ),
    ]
    assert [(e.title, e.date.isoformat(), e.venue) for e in events] == [
        (
            "Concertul de deschidere al Concursului Internațional George Enescu",
            "2027-08-23T19:00:00",
            "Ateneul Român",
        ),
        # A time printed after the venue lines is not the event's start time.
        ("Recital la Sibiu", "2027-08-24T19:00:00", "Forumul German – Sala Oglinzilor, Sibiu"),
    ]
    assert events[0].url.startswith(enescu.COMPETITION_EVENTS_URL)


def test_reader_url_keeps_the_official_https_source():
    assert enescu.reader_url(enescu.COMPETITION_EVENTS_URL) == (
        "https://r.jina.ai/https://festivalenescu.ro/ro/"
        "concursul-international-george-enescu/evenimente"
    )


def test_completed_competition_can_return_zero_future_events():
    completed_markdown = """Title: Evenimente

Markdown Content:
Sâmbătă 19 Septembrie 2026

 18:00

 Ateneul Român

## [Finală](https://festivalenescu.ro/ro/old-concert)
"""
    empty_festival_markdown = """Title: Program concerte

Markdown Content:
# Program oficial - Festivalul Internațional George Enescu
"""
    # One transient challenge is retried instead of failing the run.
    with patch.object(enescu, "fetch_page", side_effect=[
        "Title: Just a moment...\n", empty_festival_markdown, completed_markdown,
    ]):
        assert enescu.scrape() == []
    assert enescu.ALLOW_EMPTY_RESULTS is True


def test_page_without_programme_is_not_an_empty_season():
    with patch.object(enescu, "fetch_page", side_effect=["", "Title: Eroare\n"]):
        with pytest.raises(ValueError, match="no verifiable programme"):
            enescu.scrape()


def test_cloudflare_challenge_cannot_be_mistaken_for_empty_season():
    with patch.object(enescu, "fetch_page", side_effect=[
        *["Title: Just a moment...\n"] * enescu.CHALLENGE_ATTEMPTS,
        "Title: Evenimente\n# Programul evenimentelor\n",
    ]):
        with pytest.raises(ValueError, match="blocked"):
            enescu.scrape()
