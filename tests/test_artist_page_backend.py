import json
import threading
from types import SimpleNamespace as NS

import pytest
import requests
import tornado.web
from tornado.testing import AsyncHTTPTestCase, gen_test

from mopidy_mowecl import misc_utils
from mopidy_mowecl.misc_utils import MusicBrainzWrapper
from mopidy_mowecl.web_api_extra import FavoriteArtistsCache, GetMusicBrainzData

# --- MusicBrainzWrapper -----------------------------------------------------


class FakeResponse:
    def __init__(self, status, payload=None, headers=None):
        self.status_code = status
        self._payload = payload
        self.headers = headers or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


class FakeSession:
    """Serves queued responses per URL prefix; records calls."""

    def __init__(self, routes):
        self.headers = {}
        self.routes = routes  # prefix -> list of FakeResponse
        self.calls = []

    def get(self, url, params=None, timeout=None):
        assert timeout is not None, "outside calls must have a timeout"
        self.calls.append((url, params, dict(self.headers)))
        for prefix, responses in self.routes.items():
            if url.startswith(prefix):
                return responses.pop(0)
        raise AssertionError(f"unexpected url {url}")


MB_SEARCH = "https://musicbrainz.org/ws/2/artist/"
MB_LOOKUP = "https://musicbrainz.org/ws/2/artist/abc"
WIKIDATA = "https://www.wikidata.org/"
WIKIPEDIA = "https://en.wikipedia.org/"

SEARCH_OK = {
    "artists": [
        {"id": "other", "name": "Radiohead Tribute"},
        {"id": "abc", "name": "Radiohead"},
    ]
}
LOOKUP_OK = {
    "name": "Radiohead",
    "type": "Group",
    "disambiguation": "",
    "begin-area": {"name": "Abingdon-on-Thames"},
    "area": None,
    "life-span": {"begin": "1985", "end": None, "ended": False},
    "relations": [
        {"type": "wikidata", "url": {"resource": "https://wikidata.org/Q44190"}}
    ],
}
WIKIDATA_OK = {
    "sitelinks": {"enwiki": {"url": "https://en.wikipedia.org/wiki/Radiohead"}}
}
WIKIPEDIA_OK = {"query": {"pages": {"1": {"extract": "English rock band."}}}}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    sleeps = []
    monkeypatch.setattr(misc_utils.time, "sleep", sleeps.append)
    return sleeps


def _routes(search):
    # Lookup must be matched before the search prefix.
    return {
        MB_LOOKUP: [FakeResponse(200, LOOKUP_OK)],
        MB_SEARCH: search,
        WIKIDATA: [FakeResponse(200, WIKIDATA_OK)],
        WIKIPEDIA: [FakeResponse(200, WIKIPEDIA_OK)],
    }


def test_artist_data_parsed_and_user_agent_sent():
    session = FakeSession(_routes([FakeResponse(200, SEARCH_OK)]))
    result = MusicBrainzWrapper(session).get_artist_data("Radiohead")

    assert result == {
        "name": "Radiohead",
        "type": "Group",
        "description": None,
        "begin_area": "Abingdon-on-Thames",
        "current_area": None,
        "wikipedia_url": "https://en.wikipedia.org/wiki/Radiohead",
        "wikipedia_extract": "English rock band.",
        "life_span": {"begin": "1985", "end": None, "ended": False},
    }
    # Wikidata rejects requests without a User-Agent (HTTP 403).
    for _url, _params, headers in session.calls:
        assert headers["User-Agent"].startswith("mopidy_mowecl")
    wikipedia_params = session.calls[-1][1]
    assert wikipedia_params["titles"] == "Radiohead"


def test_search_retries_once_on_503(no_sleep):
    busy = FakeResponse(503, headers={"Retry-After": "1"})
    session = FakeSession(_routes([busy, FakeResponse(200, SEARCH_OK)]))
    result = MusicBrainzWrapper(session).get_artist_data("Radiohead")

    assert result["name"] == "Radiohead"
    assert no_sleep == [1.0]


def test_search_fails_fast_when_busy(no_sleep):
    busy = [
        FakeResponse(503, headers={"Retry-After": "60"}),
        FakeResponse(503, headers={"Retry-After": "60"}),
    ]
    session = FakeSession(_routes(busy))
    with pytest.raises(requests.HTTPError):
        MusicBrainzWrapper(session).get_artist_data("Radiohead")
    # Retry-After is capped so a busy server cannot stall the request long.
    assert no_sleep == [MusicBrainzWrapper.MAX_RETRY_AFTER]


def test_no_artist_found():
    session = FakeSession({MB_SEARCH: [FakeResponse(200, {"artists": []})]})
    assert MusicBrainzWrapper(session).get_artist_data("Nobody") is None


# --- FavoriteArtistsCache ---------------------------------------------------


class FakeFavorites:
    def __init__(self, ids):
        self.ids = ids
        self.fetches = 0

    def artists_paginated(self):
        self.fetches += 1
        return [NS(id=i) for i in self.ids]


def _backend(favorites):
    return NS(session=NS(user=NS(favorites=favorites)))


def test_favorites_cache_ttl():
    now = [0.0]
    favorites = FakeFavorites([1, 2])
    cache = FavoriteArtistsCache(ttl=10, clock=lambda: now[0])
    backend = _backend(favorites)

    assert cache.get(backend) == ["1", "2"]
    favorites.ids = [1, 2, 3]
    now[0] = 9
    assert cache.get(backend) == ["1", "2"]
    assert favorites.fetches == 1
    now[0] = 11
    assert cache.get(backend) == ["1", "2", "3"]
    assert favorites.fetches == 2


def test_favorites_cache_add_remove_in_place():
    favorites = FakeFavorites([1, 2])
    cache = FavoriteArtistsCache(ttl=10, clock=lambda: 0.0)
    backend = _backend(favorites)
    cache.add(5)  # nothing cached yet: no-op
    assert cache.get(backend) == ["1", "2"]

    cache.add(5)
    cache.add(5)
    cache.remove("1")
    assert cache.get(backend) == ["2", "5"]
    assert favorites.fetches == 1


# --- Handlers do not block the IO loop ---------------------------------------


class SlowWrapper:
    def __init__(self):
        self.release = threading.Event()

    def get_artist_data(self, artist_name):
        assert self.release.wait(timeout=5), "IO loop was blocked"
        return {"name": artist_name}


class PingHandler(tornado.web.RequestHandler):
    def get(self):
        self.finish("pong")


class TestNonBlocking(AsyncHTTPTestCase):
    def get_app(self):
        self.wrapper = SlowWrapper()
        return tornado.web.Application(
            [
                (
                    "/mb",
                    GetMusicBrainzData,
                    {"musicbrainz_wrapper": self.wrapper},
                ),
                ("/ping", PingHandler),
            ]
        )

    @gen_test(timeout=10)
    async def test_slow_lookup_does_not_block_other_requests(self):
        slow = self.http_client.fetch(self.get_url("/mb?artist_name=X"))
        ping = await self.http_client.fetch(self.get_url("/ping"))
        assert ping.body == b"pong"
        assert not slow.done()

        self.wrapper.release.set()
        response = await slow
        assert json.loads(response.body) == {"name": "X"}

    @gen_test(timeout=10)
    async def test_lookup_failure_returns_502(self):
        def fail(artist_name):
            raise requests.HTTPError("503 busy")

        self.wrapper.get_artist_data = fail
        response = await self.http_client.fetch(
            self.get_url("/mb?artist_name=X"), raise_error=False
        )
        assert response.code == 502
        assert json.loads(response.body) == {"error": "503 busy"}
