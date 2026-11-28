from datetime import datetime

from bs4 import BeautifulSoup

from scrapers.music import expirat


def _card(title: str, path: str, date_text: str) -> str:
    return f"""
<div class="col-sm-12 slot" data-event-list="item">
  <div class="box event-is-future event-single-day">
    <div class="desc">
      <a href="{path}?ica_source=HPWhitelabel&amp;ica_medium=whitelabel"><h1>{title}</h1></a>
      <div class="date-location">
        <p>Expirat Halele Carol, București</p>
        <p>{date_text}                    acces de la 20:00</p>
      </div>
    </div>
  </div>
</div>
"""


EXPIRAT_HTML = (
    _card(
        "byron • Triptic: Electric / Acustic / Improv",
        "/bilete-byron-triptic-128427/",
        "marți, 1 decembrie, ora 20:45",
    )
    + _card("Holy Molly - aproape", "/bilete-holy-molly-134555/", "miercuri, 2 decembrie")
    + _card("Next year", "/bilete-next-year-1/", "miercuri, 20 ianuarie '27, ora 21:30")
)


def test_scrape_reads_official_iabilet_cards(monkeypatch):
    requests = []

    def fake_fetch_page(url, **kwargs):
        requests.append((url, kwargs))
        return EXPIRAT_HTML

    monkeypatch.setattr(expirat, "fetch_page", fake_fetch_page)

    events = expirat.scrape()

    assert requests == [
        ("https://expirat.iabilet.ro/", {"needs_js": False}),
    ]
    assert events[0].title == "byron • Triptic: Electric / Acustic / Improv"
    assert events[0].artist == "byron"
    assert events[0].venue == "Expirat Halele Carol"
    assert events[0].url == "https://expirat.iabilet.ro/bilete-byron-triptic-128427/"
    assert events[0].source == "expirat"


def test_card_dates_use_explicit_or_rolled_over_years():
    soup = BeautifulSoup(EXPIRAT_HTML, "html.parser")
    today = datetime(2026, 12, 2, 12, 0)
    events = [
        expirat.parse_card(card, today)
        for card in soup.select('[data-event-list="item"]')
    ]

    assert [event.date for event in events] == [
        datetime(2027, 12, 1, 20, 45),  # day already passed this year
        datetime(2026, 12, 2, 0, 0),  # today, no advertised time
        datetime(2027, 1, 20, 21, 30),  # explicit '27 suffix
    ]


def test_expirat_zero_results_are_monitored():
    assert expirat.MIN_EXPECTED_EVENTS == 1
