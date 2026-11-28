import json
from datetime import datetime
from unittest.mock import patch

import pytest

from scrapers.theatre import cuibul


def _occurrence(occurrence_id: int, name: str, start_ms: int, listing: str) -> dict:
    # Shape from the official feed (archived 2026-05-21).
    return {
        "occurenceID": occurrence_id,
        "occurenceName": name,
        "occurenceStartDate": start_ms,
        "occurenceListingStartDateWeb": listing,
        "locationOccurenceLabel": (
            "Cuibul Artiștilor - Facultatea de Inginerie a Instalațiilor, București"
        ),
    }


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 5, 20, 12, 0)


def test_scrape_reads_listed_occurrences_in_bucharest_time():
    feed = {"result": [
        # 2026-05-21T16:00Z is 19:00 in Bucharest (EEST).
        _occurrence(3116, "ATARAXIA", 1779379200000, "2026-05-16T23:07:02.000Z"),
        _occurrence(3117, "ATARAXIA", 1779386400000, "2026-05-16T23:07:02.000Z"),
        _occurrence(3200, "Încă nelistat", 1779386400000, "2026-05-25T00:00:00.000Z"),
    ]}

    with patch.object(cuibul, "fetch_page", return_value=json.dumps(feed)) as fetch, \
         patch.object(cuibul, "datetime", FixedDatetime):
        events = cuibul.scrape()

    fetch.assert_called_once_with(cuibul.OCCURRENCES_URL)
    assert [(e.title, e.date) for e in events] == [
        ("ATARAXIA", datetime(2026, 5, 21, 19, 0)),
        ("ATARAXIA", datetime(2026, 5, 21, 21, 0)),
    ]
    assert events[0].url == f"{cuibul.BASE_URL}/spectacol/ataraxia"
    assert events[0].venue.startswith("Cuibul Artiștilor - Facultatea")


def test_slug_matches_official_routes():
    assert cuibul.slugify("Încă o Dată, -EM!") == "inca-o-data-em"


def test_empty_feed_is_an_accepted_empty_programme():
    with patch.object(cuibul, "fetch_page", return_value='{"result":[]}'):
        assert cuibul.scrape() == []
    assert cuibul.ALLOW_EMPTY_RESULTS is True


def test_unexpected_feed_shape_fails_loudly():
    with patch.object(cuibul, "fetch_page", return_value='{"error":"Not Found"}'):
        with pytest.raises(ValueError):
            cuibul.scrape()
