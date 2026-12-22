import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pykka
import tornado.web
from tornado.ioloop import IOLoop

logger = logging.getLogger(__name__)

# Handlers run in Mopidy's single Tornado IO loop, which also serves the
# Mopidy WebSocket/RPC API. Anything that blocks (outside HTTP APIs, Tidal
# calls, waiting on actors) is run in this pool so that a slow upstream
# service never stalls the whole web server.
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="mowecl")


def run_blocking(func, *args):
    """Run ``func(*args)`` in the worker pool; await the result."""
    return IOLoop.current().run_in_executor(_executor, func, *args)


def _get_actor(actor_ref):
    """Return the actor instance behind an ActorRef.

    pykka >= 4 keeps a weakref (``_actor_weakref``); pykka 3 kept the actor
    itself (``_actor``).
    """
    weakref = getattr(actor_ref, "_actor_weakref", None)
    if weakref is not None:
        return weakref()
    return actor_ref._actor


def get_tidal_backend(core):
    """Return the TidalBackend actor instance, or None if unavailable."""
    try:
        from mopidy_tidal.backend import TidalBackend
    except ImportError:
        return None

    for backend in core.backends.get():
        if backend.actor_ref.actor_class == TidalBackend:
            return _get_actor(backend.actor_ref)
    return None


class FavoriteArtistsCache:
    """Tidal favorite artist ids, cached for ``ttl`` seconds.

    Fetching all favorites from Tidal takes seconds; the artist page asks
    for them each time it is opened. Adds and removes done through mowecl
    update the cache in place; changes made elsewhere show up after ``ttl``.
    """

    def __init__(self, ttl=300, clock=time.monotonic):
        self.ttl = ttl
        self.clock = clock
        self._lock = threading.Lock()
        self._ids = None
        self._fetched_at = 0.0

    def get(self, backend):
        with self._lock:
            if self._ids is not None and (
                self.clock() - self._fetched_at < self.ttl
            ):
                return list(self._ids)
        favorites = backend.session.user.favorites
        ids = [str(a.id) for a in favorites.artists_paginated()]
        with self._lock:
            self._ids = ids
            self._fetched_at = self.clock()
        return list(ids)

    def add(self, artist_id):
        with self._lock:
            if self._ids is not None and str(artist_id) not in self._ids:
                self._ids.append(str(artist_id))

    def remove(self, artist_id):
        with self._lock:
            if self._ids is not None and str(artist_id) in self._ids:
                self._ids.remove(str(artist_id))


class CorsHandler(tornado.web.RequestHandler):
    allowed_methods = "GET, OPTIONS"

    def set_default_headers(self):
        # TODO: reuse settings from mopidy HTTP ?
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", self.allowed_methods)

    def options(self, *args):
        self.set_status(204)
        self.finish()

    def finish_error(self, status, message):
        self.set_status(status)
        self.finish(json.dumps({"error": message}))


class TidalHandler(CorsHandler):
    def initialize(self, config, core, favorites_cache=None):
        self.config = config
        self.core = core
        self.favorites_cache = favorites_cache

    async def get_tidal_backend(self):
        """Return the Tidal backend, or finish with 503 and return None."""
        backend = await run_blocking(get_tidal_backend, self.core)
        if backend is None:
            self.finish_error(503, "Tidal backend not available")
        return backend

    def get_artist_id(self):
        """Return the artist_uri id, or finish with 400 and return None."""
        artist_uri = self.get_arguments("artist_uri")
        if len(artist_uri) == 0:
            self.finish_error(400, "needs artist_uri parameter")
            return None
        return artist_uri[0].split(":")[-1]


class AddToPlaylistRequestHandler(TidalHandler):
    allowed_methods = "POST, GET, OPTIONS"

    async def get(self):
        playlist_uri = self.get_arguments("playlist_uri")
        track_uri = self.get_arguments("track_uri")
        if len(playlist_uri) == 0 or len(track_uri) == 0:
            self.set_status(400)
            self.finish("Error: needs playlist_uri and track_uri parameters")
            return
        backend = await self.get_tidal_backend()
        if backend is None:
            return
        playlist_uri = playlist_uri[0]
        playlist_id = playlist_uri.split(":")[-1]
        track_ids = [uri.split(":")[-1] for uri in track_uri]

        def add():
            upstream_playlist = backend.session.playlist(playlist_id)
            res = upstream_playlist.add(track_ids)
            backend.playlists._playlists.prune(playlist_uri)
            return res

        res = await run_blocking(add)
        logger.info(f"Added {res} to playlist {playlist_id}")
        self.finish(f"Added {res} to playlist {playlist_id}")


class GetLastFMData(CorsHandler):
    def initialize(self, last_fm_wrapper):
        self.last_fm_wrapper = last_fm_wrapper

    async def get(self):
        artist_name = self.get_arguments("artist_name")[0]
        result = await run_blocking(
            self.last_fm_wrapper.get_artist_data, artist_name
        )
        self.finish(json.dumps(result))


class GetMusicBrainzData(CorsHandler):
    def initialize(self, musicbrainz_wrapper):
        self.musicbrainz_wrapper = musicbrainz_wrapper

    async def get(self):
        artist_name = self.get_argument("artist_name", "").strip()
        if not artist_name:
            self.finish_error(400, "needs artist_name parameter")
            return
        try:
            result = await run_blocking(
                self.musicbrainz_wrapper.get_artist_data, artist_name
            )
        except Exception as e:
            logger.warning(
                f"MusicBrainz lookup failed for {artist_name!r}: {e}"
            )
            self.finish_error(502, str(e))
            return
        self.finish(json.dumps(result))


class TidalFavoriteArtistHandler(TidalHandler):
    allowed_methods = "POST, GET, DELETE, OPTIONS"

    async def get(self):
        artist_id = self.get_artist_id()
        if artist_id is None:
            return
        backend = await self.get_tidal_backend()
        if backend is None:
            return
        ids = await run_blocking(self.favorites_cache.get, backend)
        self.finish(json.dumps({"is_favorite": str(artist_id) in ids}))

    async def post(self):
        artist_id = self.get_artist_id()
        if artist_id is None:
            return
        backend = await self.get_tidal_backend()
        if backend is None:
            return
        await run_blocking(backend.session.user.favorites.add_artist, artist_id)
        self.favorites_cache.add(artist_id)
        logger.info(f"Added artist {artist_id} to Tidal favorites")
        self.finish(json.dumps({"ok": True}))

    async def delete(self):
        artist_id = self.get_artist_id()
        if artist_id is None:
            return
        backend = await self.get_tidal_backend()
        if backend is None:
            return
        await run_blocking(
            backend.session.user.favorites.remove_artist, artist_id
        )
        self.favorites_cache.remove(artist_id)
        logger.info(f"Removed artist {artist_id} from Tidal favorites")
        self.finish(json.dumps({"ok": True}))


class TidalFavoriteArtistsHandler(TidalHandler):
    async def get(self):
        backend = await self.get_tidal_backend()
        if backend is None:
            return
        ids = await run_blocking(self.favorites_cache.get, backend)
        self.finish(json.dumps({"favorite_artist_ids": ids}))


def _get_ep_singles(backend, artist_id):
    try:
        artist = backend.session.artist(artist_id)
        return [
            {"name": album.name, "uri": f"tidal:album:{album.id}"}
            for album in artist.get_ep_singles()
        ]
    except Exception as e:
        logger.warning(f"Failed to get EP/Singles for artist {artist_id}: {e}")
        return []


class TidalArtistEpSinglesHandler(TidalHandler):
    async def get(self):
        artist_id = self.get_artist_id()
        if artist_id is None:
            return
        backend = await self.get_tidal_backend()
        if backend is None:
            return
        result = await run_blocking(_get_ep_singles, backend, artist_id)
        self.finish(json.dumps(result))


def _serialize_artist(artist):
    return {
        "__model__": "Artist",
        "uri": f"tidal:artist:{artist.id}",
        "name": artist.name,
    }


def _serialize_artists(artists):
    return [_serialize_artist(a) for a in (artists or [])]


def _serialize_album(album, with_artists=True):
    result = {
        "__model__": "Album",
        "uri": f"tidal:album:{album.id}",
        "name": album.name,
    }
    if with_artists:
        result["artists"] = _serialize_artists(getattr(album, "artists", None))
    return result


def _serialize_track(track):
    duration = getattr(track, "duration", None)
    album = getattr(track, "album", None)
    return {
        "__model__": "Track",
        "uri": f"tidal:track:{track.id}",
        "name": track.name,
        "length": None if duration is None else int(duration * 1000),
        "artists": _serialize_artists(getattr(track, "artists", None)),
        "album": (None if album is None else _serialize_album(album, False)),
    }


def serialize_tidal_search(api_results):
    """Convert tidalapi ``session.search`` results to Mopidy-shaped dicts."""
    return {
        "artists": [
            _serialize_artist(a) for a in (api_results.get("artists") or [])
        ],
        "albums": [
            _serialize_album(a) for a in (api_results.get("albums") or [])
        ],
        "tracks": [
            _serialize_track(t) for t in (api_results.get("tracks") or [])
        ],
    }


class TidalSearchHandler(TidalHandler):
    async def get(self):
        query = self.get_argument("query", "").strip()
        if not query:
            self.finish_error(400, "needs query parameter")
            return
        backend = await self.get_tidal_backend()
        if backend is None:
            return

        def search():
            from tidalapi import Album, Artist, Track

            results = backend.session.search(
                query, models=[Artist, Album, Track], limit=50
            )
            return serialize_tidal_search(results)

        try:
            payload = await run_blocking(search)
        except Exception as e:
            logger.warning(f"Tidal search failed for {query!r}: {e}")
            self.finish_error(502, str(e))
            return
        self.finish(json.dumps(payload))


def _get_history_actor():
    from .tracklist_history import TracklistHistoryFrontend

    return pykka.ActorRegistry.get_by_class(TracklistHistoryFrontend)[0].proxy()


class TracklistHistoryHandler(CorsHandler):
    async def get(self):
        info = await run_blocking(lambda: _get_history_actor().get_info().get())
        self.finish(json.dumps(info))


class TracklistHistoryRestoreHandler(CorsHandler):
    allowed_methods = "POST, OPTIONS"

    async def post(self):
        direction = self.get_argument("direction")
        if direction not in ("back", "forward"):
            self.finish_error(400, "direction must be 'back' or 'forward'")
            return
        info = await run_blocking(
            lambda: _get_history_actor().restore(direction).get()
        )
        self.finish(json.dumps(info))
