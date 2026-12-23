import logging
from functools import lru_cache
from urllib.parse import quote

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


class ArtistInfoWrapper:
    """Fetch artist data from TheAudioDB, falling back to Wikipedia.

    Wikipedia (located through Wikidata) is only queried when TheAudioDB is
    unavailable, does not know the artist, or has no biography for them.
    """

    # "123" is the free API key, shared by all users (30 requests/minute).
    AUDIODB_API = "https://www.theaudiodb.com/api/v1/json/123"
    WIKIDATA_API = "https://www.wikidata.org/w/api.php"
    WIKIPEDIA_URL = "https://en.wikipedia.org"

    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.session.headers["Accept"] = "application/json"

    def _get_json(self, url, params):
        resp = self.session.get(url, params=params, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        return resp.json()

    # Each source is cached separately. Failures raise, so they are not
    # cached, and a temporary failure of one source is retried next time.
    # TODO: add TTL on caches
    # Wrappers live as long as the Mopidy process: no leak concern.
    @lru_cache(maxsize=1000)  # noqa: B019
    def _get_audiodb_artist(self, artist_name):
        data = self._get_json(
            f"{self.AUDIODB_API}/search.php", {"s": artist_name}
        )
        artists = data.get("artists") or []
        return artists[0] if artists else None

    def _get_wikipedia_title(self, artist_name, musicbrainz_id):
        # P434 is the MusicBrainz artist ID: only music artists have one.
        if musicbrainz_id:
            search = f"haswbstatement:P434={musicbrainz_id}"
        else:
            quoted_name = artist_name.replace('"', " ")
            search = f'"{quoted_name}" haswbstatement:P434'
        data = self._get_json(
            self.WIKIDATA_API,
            {
                "action": "query",
                "list": "search",
                "srsearch": search,
                "srlimit": 10,
                "format": "json",
            },
        )
        ids = [item["title"] for item in data["query"]["search"]]
        if not ids:
            return None
        data = self._get_json(
            self.WIKIDATA_API,
            {
                "action": "wbgetentities",
                "ids": "|".join(ids),
                "props": "labels|sitelinks",
                "sitefilter": "enwiki",
                "format": "json",
            },
        )
        wanted = artist_name.casefold()
        for entity_id in ids:
            entity = data["entities"][entity_id]
            title = entity.get("sitelinks", {}).get("enwiki", {}).get("title")
            names = {
                label["value"].casefold()
                for label in entity.get("labels", {}).values()
            }
            # The search also matches descriptions, members, etc.: without an
            # ID, require the exact name rather than show another artist.
            if title and (musicbrainz_id or wanted in names):
                return title
        return None

    @lru_cache(maxsize=1000)  # noqa: B019
    def _get_wikipedia_bio(self, artist_name, musicbrainz_id):
        title = self._get_wikipedia_title(artist_name, musicbrainz_id)
        if not title:
            return None
        data = self._get_json(
            f"{self.WIKIPEDIA_URL}/w/api.php",
            {
                "action": "query",
                "prop": "extracts",
                "format": "json",
                "exintro": 1,
                "explaintext": 1,
                "titles": title,
            },
        )
        page = next(iter(data["query"]["pages"].values()))
        if not page.get("extract"):
            return None
        path = quote(title.replace(" ", "_"))
        return {
            "bio": page["extract"],
            "source": "Wikipedia",
            "url": f"{self.WIKIPEDIA_URL}/wiki/{path}",
        }

    def get_artist_data(self, artist_name):
        """Return the artist data, or None if no source knows the artist.

        Raises if nothing was found and a source could not be queried.
        """
        error = None
        artist = None
        try:
            artist = self._get_audiodb_artist(artist_name)
        except (requests.RequestException, ValueError) as e:
            logger.warning(f"TheAudioDB lookup failed for {artist_name!r}: {e}")
            error = e

        result = None
        if artist:
            bio = artist.get("strBiography") or artist.get("strBiographyEN")
            result = {
                "name": artist["strArtist"],
                "genre": artist.get("strGenre") or None,
                # Some values contain stray soft hyphens.
                "origin": (artist.get("strCountry") or "").replace("\xad", "")
                or None,
                "bio": bio or None,
                "source": "TheAudioDB",
                "url": "https://www.theaudiodb.com/artist/"
                f"{artist['idArtist']}",
            }
            if bio:
                return result

        try:
            wikipedia = self._get_wikipedia_bio(
                artist_name, (artist or {}).get("strMusicBrainzID") or None
            )
        except (requests.RequestException, ValueError, KeyError) as e:
            logger.warning(f"Wikipedia lookup failed for {artist_name!r}: {e}")
            error = error or e
            wikipedia = None

        if wikipedia:
            base = result or {
                "name": artist_name,
                "genre": None,
                "origin": None,
            }
            return {**base, **wikipedia}
        if result is None and error is not None:
            raise error
        return result
