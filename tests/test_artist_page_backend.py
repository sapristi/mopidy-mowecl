import json
import threading
from types import SimpleNamespace as NS

import pytest
import requests
import tornado.web
from tornado.testing import AsyncHTTPTestCase, gen_test

from mopidy_mowecl import misc_utils
from mopidy_mowecl.misc_utils import ArtistInfoWrapper
from mopidy_mowecl.web_api_extra import FavoriteArtistsCache, GetArtistData

# --- ArtistInfoWrapper -----------------------------------------------------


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


AUDIODB = "https://www.theaudiodb.com/"
WIKIDATA = "https://www.wikidata.org/"
WIKIPEDIA = "https://en.wikipedia.org/"

AUDIODB_ARTIST = {
    "idArtist": "111418",
    "strArtist": "Radiohead",
    "strGenre": "Alternative Rock",
    "strCountry": "Abing\xaddon, England",
    "strBiography": "AudioDB bio.",
    "strMusicBrainzID": "some-mbid",
}
AUDIODB_NO_BIO = {**AUDIODB_ARTIST, "strBiography": None}
WIKIPEDIA_OK = {"query": {"pages": {"1": {"extract": "Wikipedia bio."}}}}


def _audiodb(*artists):
    return FakeResponse(200, {"artists": list(artists) or None})


def _entity(label, bandcamp=None, **titles):
    """titles: site -> page title, e.g. enwiki="Radiohead"."""
    return {
        "labels": {"mul": {"value": label}},
        "sitelinks": {
            site: {
                "title": title,
                "url": f"https://{site[:2]}.wikipedia.org/wiki/{title}",
            }
            for site, title in titles.items()
        },
        "claims": {
            "P3283": [
                {"rank": "normal", "mainsnak": {"datavalue": {"value": value}}}
                for value in bandcamp or []
            ]
        },
    }


def _wikidata(**entities):
    """Search then entities responses."""
    return [
        FakeResponse(
            200, {"query": {"search": [{"title": id} for id in entities]}}
        ),
        FakeResponse(200, {"entities": entities}),
    ]


AUDIODB_LINK = {
    "name": "TheAudioDB",
    "url": "https://www.theaudiodb.com/artist/111418",
}
WIKIPEDIA_LINK = {
    "name": "Wikipedia",
    "url": "https://en.wikipedia.org/wiki/Radiohead",
}
BANDCAMP_LINK = {"name": "Bandcamp", "url": "https://radiohead.bandcamp.com"}
BANDCAMP_SEARCH = {
    "name": "Search on Bandcamp",
    "url": "https://bandcamp.com/search?q=Radiohead&item_type=b",
}


def test_artist_data_parsed_and_cached():
    session = FakeSession(
        {
            AUDIODB: [_audiodb(AUDIODB_ARTIST)],
            WIKIDATA: _wikidata(
                Q1=_entity(
                    "Other label",
                    bandcamp=["bad/id", "radiohead"],
                    dewiki="Radiohead",
                    enwiki="Radiohead",
                )
            ),
        }
    )
    wrapper = ArtistInfoWrapper(session)
    result = wrapper.get_artist_data("Radiohead")

    assert result == {
        "name": "Radiohead",
        "genre": "Alternative Rock",
        "origin": "Abingdon, England",
        "bio": "AudioDB bio.",
        "bio_source": "TheAudioDB",
        "links": [AUDIODB_LINK, WIKIPEDIA_LINK, BANDCAMP_LINK],
    }
    # The artist is matched by ID, not by name.
    assert session.calls[1][1]["srsearch"] == "haswbstatement:P434=some-mbid"
    # Wikidata rejects requests without a User-Agent (HTTP 403).
    for _url, _params, headers in session.calls:
        assert headers["User-Agent"].startswith("mopidy_mowecl")

    assert wrapper.get_artist_data("Radiohead") == result
    assert len(session.calls) == 3


def test_missing_bio_completed_from_wikipedia():
    session = FakeSession(
        {
            AUDIODB: [_audiodb(AUDIODB_NO_BIO)],
            WIKIDATA: _wikidata(Q1=_entity("Radiohead", enwiki="Radiohead")),
            WIKIPEDIA: [FakeResponse(200, WIKIPEDIA_OK)],
        }
    )
    result = ArtistInfoWrapper(session).get_artist_data("Radiohead")

    assert result["genre"] == "Alternative Rock"
    assert result["bio"] == "Wikipedia bio."
    assert result["bio_source"] == "Wikipedia"
    assert result["links"] == [AUDIODB_LINK, WIKIPEDIA_LINK, BANDCAMP_SEARCH]


def test_non_english_wikipedia_link():
    session = FakeSession(
        {
            AUDIODB: [_audiodb(AUDIODB_NO_BIO)],
            WIKIDATA: _wikidata(
                Q1=_entity("Radiohead", arwiki="X", frwiki="Radiohead")
            ),
        }
    )
    result = ArtistInfoWrapper(session).get_artist_data("Radiohead")
    assert result["bio"] is None
    assert (
        result["links"][1]["url"] == "https://fr.wikipedia.org/wiki/Radiohead"
    )


def test_audiodb_failure_falls_back_and_is_not_cached():
    session = FakeSession(
        {
            AUDIODB: [FakeResponse(429), _audiodb(AUDIODB_ARTIST)],
            WIKIDATA: [
                *_wikidata(
                    Q1=_entity("Radiohead Tribute", enwiki="Tribute"),
                    Q2=_entity("Radiohead", enwiki="Radiohead"),
                ),
                *_wikidata(Q2=_entity("Radiohead", enwiki="Radiohead")),
            ],
            WIKIPEDIA: [FakeResponse(200, WIKIPEDIA_OK)],
        }
    )
    wrapper = ArtistInfoWrapper(session)

    first = wrapper.get_artist_data("radiohead")
    assert first["bio_source"] == "Wikipedia"
    assert first["links"][0] == WIKIPEDIA_LINK
    second = wrapper.get_artist_data("radiohead")
    assert second["bio_source"] == "TheAudioDB"


def test_wikidata_failure_keeps_audiodb_data():
    session = FakeSession(
        {
            AUDIODB: [_audiodb(AUDIODB_ARTIST)],
            WIKIDATA: [FakeResponse(429)],
        }
    )
    result = ArtistInfoWrapper(session).get_artist_data("Radiohead")
    assert result["bio"] == "AudioDB bio."
    assert result["links"] == [AUDIODB_LINK, BANDCAMP_SEARCH]


@pytest.mark.parametrize("busy_count, found", [(2, True), (3, False)])
def test_wikidata_busy_is_retried(monkeypatch, busy_count, found):
    sleeps = []
    monkeypatch.setattr(misc_utils.time, "sleep", sleeps.append)
    busy = {"error": {"code": "cirrussearch-too-busy-error"}}
    session = FakeSession(
        {
            AUDIODB: [_audiodb(AUDIODB_ARTIST)],
            WIKIDATA: [
                *[FakeResponse(200, busy) for _ in range(busy_count)],
                *_wikidata(Q1=_entity("Radiohead", enwiki="Radiohead")),
            ],
        }
    )
    result = ArtistInfoWrapper(session).get_artist_data("Radiohead")
    assert (WIKIPEDIA_LINK in result["links"]) == found
    assert sleeps == [0.3, 0.6]


def test_all_sources_failing_raises():
    session = FakeSession(
        {AUDIODB: [FakeResponse(503)], WIKIDATA: [FakeResponse(429)]}
    )
    with pytest.raises(requests.HTTPError, match="503"):
        ArtistInfoWrapper(session).get_artist_data("Radiohead")


def test_no_artist_found():
    session = FakeSession(
        {
            AUDIODB: [_audiodb()],
            WIKIDATA: _wikidata(Q1=_entity("Someone Else", enwiki="Else")),
        }
    )
    assert ArtistInfoWrapper(session).get_artist_data("Nobody") is None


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
                    "/artist",
                    GetArtistData,
                    {"artist_info_wrapper": self.wrapper},
                ),
                ("/ping", PingHandler),
            ]
        )

    @gen_test(timeout=10)
    async def test_slow_lookup_does_not_block_other_requests(self):
        slow = self.http_client.fetch(self.get_url("/artist?artist_name=X"))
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
            self.get_url("/artist?artist_name=X"), raise_error=False
        )
        assert response.code == 502
        assert json.loads(response.body) == {"error": "503 busy"}
