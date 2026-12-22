import logging
import time
from functools import lru_cache
from urllib.parse import unquote

import pylast
import requests

logger = logging.getLogger(__name__)


class LastFMWrapper:
    def __init__(self, api_key, api_secret):
        self.client = pylast.LastFMNetwork(
            api_key=api_key, api_secret=api_secret
        )

    # TODO: add TTL on cache
    # Wrappers live as long as the Mopidy process: no leak concern.
    @lru_cache(maxsize=1000)  # noqa: B019
    def get_artist_data(self, artist_name):
        resp = self.client.search_for_artist(artist_name)
        page = resp.get_next_page()
        artist = None
        for result in page:
            if result.get_name().lower() == artist_name.lower():
                artist = result
                break
        else:
            artist = page[0]

        bio = artist.get_bio_content()
        name = artist.get_name()
        listener_count = artist.get_listener_count()
        return {
            "bio": bio,
            "name": name,
            "listener_count": listener_count,
            "url": artist.get_url(),
        }


USER_AGENT = "mopidy_mowecl/0.1 ( https://github.com/sapristi/mopidy-mowecl )"

# (connect, read) timeouts for calls to outside services, in seconds.
HTTP_TIMEOUT = (3.05, 6)


class MusicBrainzWrapper:
    """Fetch artist data from MusicBrainz, Wikidata and Wikipedia.

    MusicBrainz search sheds load with HTTP 503 when busy. Instead of
    retrying with long backoff (what musicbrainzngs does, adding up to ~20 s),
    retry once after the advertised Retry-After and otherwise fail fast.
    """

    MB_API = "https://musicbrainz.org/ws/2"
    MAX_RETRY_AFTER = 2  # seconds

    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.session.headers["Accept"] = "application/json"

    def _get_json(self, url, params=None, retry_on_503=True):
        resp = self.session.get(url, params=params, timeout=HTTP_TIMEOUT)
        if resp.status_code == 503 and retry_on_503:
            try:
                delay = float(resp.headers.get("Retry-After", 1))
            except ValueError:
                delay = 1
            time.sleep(min(max(delay, 0), self.MAX_RETRY_AFTER))
            return self._get_json(url, params, retry_on_503=False)
        resp.raise_for_status()
        return resp.json()

    def _mb_get(self, path, params):
        return self._get_json(
            f"{self.MB_API}/{path}", params={**params, "fmt": "json"}
        )

    def _get_wikipedia_url(self, wikidata_id):
        try:
            data = self._get_json(
                "https://www.wikidata.org/w/rest.php/wikibase/v1"
                f"/entities/items/{wikidata_id}",
                retry_on_503=False,
            )
            return data["sitelinks"].get("enwiki", {}).get("url")
        except (requests.RequestException, ValueError, KeyError) as e:
            logger.warning(f"Failed to fetch Wikidata for {wikidata_id}: {e}")
            return None

    def _get_wikipedia_extract(self, wikipedia_url):
        title = unquote(wikipedia_url.split("/")[-1])
        try:
            data = self._get_json(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "prop": "extracts",
                    "format": "json",
                    "exintro": "",
                    "explaintext": 1,
                    "exsectionformat": "plain",
                    "titles": title,
                },
                retry_on_503=False,
            )
            pages = data["query"]["pages"]
            return next(iter(pages.values()))["extract"]
        except (requests.RequestException, ValueError, KeyError) as e:
            logger.warning(
                f"Failed to fetch Wikipedia extract for {title}: {e}"
            )
            return None

    # TODO: add TTL on cache
    # Wrappers live as long as the Mopidy process: no leak concern.
    # Failures raise, so they are not cached.
    @lru_cache(maxsize=1000)  # noqa: B019
    def get_artist_data(self, artist_name):
        result = self._mb_get(
            "artist/", {"query": f'artist:"{artist_name}"', "limit": 10}
        )
        artists = result.get("artists") or []
        if not artists:
            return None
        found = [item["name"] for item in artists]
        logger.info(f"Searched '{artist_name}', found artists: {found}")
        wanted = artist_name.lower()
        artist_id = next(
            (a["id"] for a in artists if a["name"].lower() == wanted),
            artists[0]["id"],
        )

        artist_data = self._mb_get(f"artist/{artist_id}", {"inc": "url-rels"})

        wikidata_url = next(
            (
                (rel.get("url") or {}).get("resource")
                for rel in artist_data.get("relations") or []
                if rel.get("type") == "wikidata"
            ),
            None,
        )
        wikipedia_url = None
        wikipedia_extract = None
        if wikidata_url:
            wikipedia_url = self._get_wikipedia_url(wikidata_url.split("/")[-1])
        if wikipedia_url:
            wikipedia_extract = self._get_wikipedia_extract(wikipedia_url)

        return {
            "name": artist_data["name"],
            "type": artist_data.get("type"),  # Person or Group
            "description": artist_data.get("disambiguation") or None,
            "begin_area": (artist_data.get("begin-area") or {}).get("name"),
            "current_area": (artist_data.get("area") or {}).get("name"),
            "wikipedia_url": wikipedia_url,
            "wikipedia_extract": wikipedia_extract,
            "life_span": artist_data.get("life-span"),
        }
