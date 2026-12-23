import logging
import re
import time
from functools import lru_cache
from urllib.parse import urlencode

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
    """Fetch artist data from TheAudioDB, Wikidata and Wikipedia.

    TheAudioDB provides the main data. Wikidata provides the links to
    Wikipedia and Bandcamp. The Wikipedia introduction is only used as
    biography when TheAudioDB has none.
    """

    # "123" is the free API key, shared by all users (30 requests/minute).
    AUDIODB_API = "https://www.theaudiodb.com/api/v1/json/123"
    WIKIDATA_API = "https://www.wikidata.org/w/api.php"
    WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
    # Preferred Wikipedia languages; any other is used as a last resort.
    WIKIPEDIA_SITES = ("enwiki", "frwiki", "dewiki", "eswiki")

    BUSY_RETRY_DELAYS = (0.3, 0.6)  # seconds

    def __init__(self, session=None):
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.session.headers["Accept"] = "application/json"

    def _get_json(self, url, params):
        resp = self.session.get(url, params=params, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        return resp.json()

    def _get_mediawiki(self, url, params):
        """Query a MediaWiki API, which reports errors with HTTP 200."""
        for delay in (*self.BUSY_RETRY_DELAYS, None):
            data = self._get_json(url, {**params, "format": "json"})
            if "error" not in data:
                return data
            code = data["error"].get("code", "unknown")
            # Wikidata search is regularly too busy for a brief moment.
            if delay is None or "too-busy" not in code:
                raise requests.RequestException(f"API error: {code}")
            time.sleep(delay)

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

    @classmethod
    def _parse_wikidata_entity(cls, entity):
        sitelinks = {
            site: link
            for site, link in entity.get("sitelinks", {}).items()
            if ".wikipedia.org/" in link["url"]
        }
        site = next(
            (site for site in cls.WIKIPEDIA_SITES if site in sitelinks),
            next(iter(sitelinks), None),
        )
        # P3283 is the Bandcamp profile ID, i.e. the bandcamp.com subdomain.
        bandcamp_ids = [
            claim["mainsnak"].get("datavalue", {}).get("value", "")
            for claim in entity.get("claims", {}).get("P3283", [])
            if claim.get("rank") != "deprecated"
        ]
        bandcamp_id = next(
            (id for id in bandcamp_ids if re.fullmatch(r"[A-Za-z0-9-]+", id)),
            None,
        )
        return {
            "wikipedia_url": sitelinks[site]["url"] if site else None,
            "en_title": sitelinks.get("enwiki", {}).get("title"),
            "bandcamp_url": f"https://{bandcamp_id}.bandcamp.com"
            if bandcamp_id
            else None,
        }

    @lru_cache(maxsize=1000)  # noqa: B019
    def _get_wikidata_links(self, artist_name, musicbrainz_id):
        # P434 is the MusicBrainz artist ID: only music artists have one.
        if musicbrainz_id:
            search = f"haswbstatement:P434={musicbrainz_id}"
        else:
            quoted_name = artist_name.replace('"', " ")
            search = f'"{quoted_name}" haswbstatement:P434'
        data = self._get_mediawiki(
            self.WIKIDATA_API,
            {
                "action": "query",
                "list": "search",
                "srsearch": search,
                "srlimit": 10,
            },
        )
        ids = [item["title"] for item in data["query"]["search"]]
        if not ids:
            return None
        data = self._get_mediawiki(
            self.WIKIDATA_API,
            {
                "action": "wbgetentities",
                "ids": "|".join(ids),
                "props": "labels|sitelinks/urls|claims",
            },
        )
        wanted = artist_name.casefold()
        for entity_id in ids:
            entity = data["entities"][entity_id]
            names = {
                label["value"].casefold()
                for label in entity.get("labels", {}).values()
            }
            # The search also matches descriptions, members, etc.: without an
            # ID, require the exact name rather than show another artist.
            if musicbrainz_id or wanted in names:
                links = self._parse_wikidata_entity(entity)
                if links["wikipedia_url"] or links["bandcamp_url"]:
                    return links
        return None

    @lru_cache(maxsize=1000)  # noqa: B019
    def _get_wikipedia_extract(self, title):
        data = self._get_mediawiki(
            self.WIKIPEDIA_API,
            {
                "action": "query",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "titles": title,
            },
        )
        page = next(iter(data["query"]["pages"].values()))
        return page.get("extract") or None

    def get_artist_data(self, artist_name):
        """Return the artist data, or None if no source knows the artist.

        Raises if nothing was found and a source could not be queried.
        """
        errors = []

        def attempt(source, func, *args):
            try:
                return func(*args)
            except (requests.RequestException, ValueError, KeyError) as e:
                logger.warning(f"{source} failed for {artist_name!r}: {e}")
                errors.append(e)
                return None

        artist = (
            attempt("TheAudioDB", self._get_audiodb_artist, artist_name) or {}
        )
        wikidata = (
            attempt(
                "Wikidata",
                self._get_wikidata_links,
                artist_name,
                artist.get("strMusicBrainzID") or None,
            )
            or {}
        )
        if not artist and not wikidata:
            if errors:
                raise errors[0]
            return None

        bio = artist.get("strBiography") or artist.get("strBiographyEN")
        bio_source = "TheAudioDB"
        if not bio and wikidata.get("en_title"):
            bio = attempt(
                "Wikipedia", self._get_wikipedia_extract, wikidata["en_title"]
            )
            bio_source = "Wikipedia"

        name = artist.get("strArtist") or artist_name
        links = []
        if artist:
            links.append(
                {
                    "name": "TheAudioDB",
                    "url": "https://www.theaudiodb.com/artist/"
                    f"{artist['idArtist']}",
                }
            )
        if wikidata.get("wikipedia_url"):
            links.append(
                {"name": "Wikipedia", "url": wikidata["wikipedia_url"]}
            )
        if wikidata.get("bandcamp_url"):
            links.append({"name": "Bandcamp", "url": wikidata["bandcamp_url"]})
        else:
            # item_type=b: artists and labels
            query = urlencode({"q": name, "item_type": "b"})
            links.append(
                {
                    "name": "Search on Bandcamp",
                    "url": f"https://bandcamp.com/search?{query}",
                }
            )

        return {
            "name": name,
            "genre": artist.get("strGenre") or None,
            # Some values contain stray soft hyphens.
            "origin": (artist.get("strCountry") or "").replace("\xad", "")
            or None,
            "bio": bio or None,
            "bio_source": bio_source if bio else None,
            "links": links,
        }
