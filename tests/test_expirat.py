from datetime import datetime

from scrapers.music import expirat


def _card(href: str, title: str, when: str) -> str:
    return f"""
<div data-event-list="item">
  <div class="box event-is-future">
    <a href="{href}?ica_source=HPWhitelabel"><img alt="{title}"></a>
    <div class="desc">
      <a href="{href}?ica_source=HPWhitelabel"><h1>{title}</h1></a>
      <div class="date-location">
        <p>Expirat Halele Carol, București</p>
        <p>{when}                    acces de la 20:00</p>
      </div>
    </div>
  </div>
</div>
"""


EXPIRAT_HTML = (
    _card(
        "/bilete-vama-134874/",
        "Concert Vama la Expirat",
        "miercuri, 20 ianuarie '27, ora 21:30",
    )
    + _card(
        "/bilete-byron-o-triptic-electric-acustic-improv-128427/",
        "byron • Triptic: Electric / Acustic / Improv",
        "marți, 1 decembrie, ora 20:45",
    )
    + _card("/bilete-revelion-135000/", "Revelion la Expirat", "joi, 31 decembrie")
)


def test_scrape_reads_official_iabilet_cards(monkeypatch):
    requests = []

    def fake_fetch_page(url, **kwargs):
        requests.append((url, kwargs))
        return EXPIRAT_HTML

    class FixedDatetime(datetime):
        @classmethod
        def now(cls):
            return cls(2026, 11, 29, 12, 0)

    monkeypatch.setattr(expirat, "fetch_page", fake_fetch_page)
    monkeypatch.setattr(expirat, "datetime", FixedDatetime)

    events = expirat.scrape()

    assert requests == [
        ("https://expirat.iabilet.ro/", {"needs_js": False}),
    ]
    assert [(event.title, event.date) for event in events] == [
        ("byron • Triptic: Electric / Acustic / Improv", datetime(2026, 12, 1, 20, 45)),
        ("Revelion la Expirat", datetime(2026, 12, 31)),
        ("Concert Vama la Expirat", datetime(2027, 1, 20, 21, 30)),
    ]
    assert events[0].artist == "byron"
    assert events[0].venue == "Expirat Halele Carol"
    assert events[0].url == (
        "https://expirat.iabilet.ro/bilete-byron-o-triptic-electric-acustic-improv-128427/"
    )
    assert events[0].source == "expirat"


def test_expirat_zero_results_are_monitored():
    assert expirat.MIN_EXPECTED_EVENTS == 1
