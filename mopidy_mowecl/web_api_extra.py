import json
import logging

import pykka
import tornado.web

logger = logging.getLogger(__name__)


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


class AddToPlaylistRequestHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        # TODO: reuse settings from mopidy HTTP ?
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")

    def initialize(self, config, core):
        self.config = config
        self.core = core

    def get_tidal_backend(self):
        return get_tidal_backend(self.core)

    def get(self):
        backend = self.get_tidal_backend()

        playlist_uri = self.get_arguments("playlist_uri")
        track_uri = self.get_arguments("track_uri")
        if len(playlist_uri) == 0 or len(track_uri) == 0:
            self.set_status(400)
            self.finish("Error: needs playlist_uri and track_uri parameters")
        playlist_uri = playlist_uri[0]

        playlist_id = playlist_uri.split(":")[-1]
        track_ids = [uri.split(":")[-1] for uri in track_uri]

        upstream_playlist = backend.session.playlist(playlist_id)
        res = upstream_playlist.add(track_ids)
        backend.playlists._playlists.prune(playlist_uri)

        logger.info(f"Added {res} to playlist {playlist_id}")

        self.finish(f"Added {res} to playlist {playlist_id}")


class GetLastFMData(tornado.web.RequestHandler):
    def set_default_headers(self):
        # TODO: reuse settings from mopidy HTTP ?
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")

    def initialize(self, last_fm_wrapper):
        self.last_fm_wrapper = last_fm_wrapper

    def get(self):
        artist_name = self.get_arguments("artist_name")[0]
        result = self.last_fm_wrapper.get_artist_data(artist_name)
        self.finish(json.dumps(result))


class GetMusicBrainzData(tornado.web.RequestHandler):
    def set_default_headers(self):
        # TODO: reuse settings from mopidy HTTP ?
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")

    def initialize(self, musicbrainz_wrapper):
        self.musicbrainz_wrapper = musicbrainz_wrapper

    def get(self):
        artist_name = self.get_arguments("artist_name")[0]
        result = self.musicbrainz_wrapper.get_artist_data(artist_name)
        self.finish(json.dumps(result))


class TidalFavoriteArtistHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header(
            "Access-Control-Allow-Methods", "POST, GET, DELETE, OPTIONS"
        )

    def initialize(self, config, core):
        self.config = config
        self.core = core

    def get_tidal_backend(self):
        return get_tidal_backend(self.core)

    def _get_artist_id(self):
        artist_uri = self.get_arguments("artist_uri")
        if len(artist_uri) == 0:
            self.set_status(400)
            self.finish("Error: needs artist_uri parameter")
            return None
        return artist_uri[0].split(":")[-1]

    def get(self):
        backend = self.get_tidal_backend()
        if backend is None:
            self.set_status(503)
            self.finish(json.dumps({"error": "Tidal backend not available"}))
            return
        artist_id = self._get_artist_id()
        if artist_id is None:
            return
        favorites = backend.session.user.favorites
        fav_artist_ids = [str(a.id) for a in favorites.artists_paginated()]
        is_favorite = str(artist_id) in fav_artist_ids
        self.finish(json.dumps({"is_favorite": is_favorite}))

    def post(self):
        backend = self.get_tidal_backend()
        if backend is None:
            self.set_status(503)
            self.finish(json.dumps({"error": "Tidal backend not available"}))
            return
        artist_id = self._get_artist_id()
        if artist_id is None:
            return
        backend.session.user.favorites.add_artist(artist_id)
        logger.info(f"Added artist {artist_id} to Tidal favorites")
        self.finish(json.dumps({"ok": True}))

    def delete(self):
        backend = self.get_tidal_backend()
        if backend is None:
            self.set_status(503)
            self.finish(json.dumps({"error": "Tidal backend not available"}))
            return
        artist_id = self._get_artist_id()
        if artist_id is None:
            return
        backend.session.user.favorites.remove_artist(artist_id)
        logger.info(f"Removed artist {artist_id} from Tidal favorites")
        self.finish(json.dumps({"ok": True}))

    def options(self):
        self.set_status(204)
        self.finish()


class TidalFavoriteArtistsHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")

    def initialize(self, config, core):
        self.config = config
        self.core = core

    def get_tidal_backend(self):
        return get_tidal_backend(self.core)

    def get(self):
        backend = self.get_tidal_backend()
        if backend is None:
            self.set_status(503)
            self.finish(json.dumps({"error": "Tidal backend not available"}))
            return
        favorites = backend.session.user.favorites
        fav_artist_ids = [str(a.id) for a in favorites.artists_paginated()]
        self.finish(json.dumps({"favorite_artist_ids": fav_artist_ids}))

    def options(self):
        self.set_status(204)
        self.finish()


class TidalArtistEpSinglesHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")

    def initialize(self, config, core):
        self.config = config
        self.core = core

    def get_tidal_backend(self):
        return get_tidal_backend(self.core)

    def get(self):
        backend = self.get_tidal_backend()
        if backend is None:
            self.set_status(503)
            self.finish(json.dumps({"error": "Tidal backend not available"}))
            return
        artist_uri = self.get_arguments("artist_uri")
        if len(artist_uri) == 0:
            self.set_status(400)
            self.finish("Error: needs artist_uri parameter")
            return
        artist_id = artist_uri[0].split(":")[-1]
        try:
            artist = backend.session.artist(artist_id)
            ep_singles = artist.get_ep_singles()
            result = [
                {
                    "name": album.name,
                    "uri": f"tidal:album:{album.id}",
                }
                for album in ep_singles
            ]
        except Exception as e:
            logger.warning(
                f"Failed to get EP/Singles for artist {artist_id}: {e}"
            )
            result = []
        self.finish(json.dumps(result))

    def options(self):
        self.set_status(204)
        self.finish()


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


class TidalSearchHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")

    def initialize(self, config, core):
        self.config = config
        self.core = core

    def get_tidal_backend(self):
        return get_tidal_backend(self.core)

    def get(self):
        backend = self.get_tidal_backend()
        if backend is None:
            self.set_status(503)
            self.finish(json.dumps({"error": "Tidal backend not available"}))
            return
        query = self.get_argument("query", "").strip()
        if not query:
            self.set_status(400)
            self.finish(json.dumps({"error": "needs query parameter"}))
            return
        try:
            from tidalapi import Album, Artist, Track

            results = backend.session.search(
                query, models=[Artist, Album, Track], limit=50
            )
            payload = serialize_tidal_search(results)
        except Exception as e:
            logger.warning(f"Tidal search failed for {query!r}: {e}")
            self.set_status(502)
            self.finish(json.dumps({"error": str(e)}))
            return
        self.finish(json.dumps(payload))

    def options(self):
        self.set_status(204)
        self.finish()


class TracklistHistoryHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")

    def _get_history_actor(self):
        from .tracklist_history import TracklistHistoryFrontend

        return pykka.ActorRegistry.get_by_class(TracklistHistoryFrontend)[
            0
        ].proxy()

    def get(self):
        info = self._get_history_actor().get_info().get()
        self.finish(json.dumps(info))

    def options(self):
        self.set_status(204)
        self.finish()


class TracklistHistoryRestoreHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")

    def _get_history_actor(self):
        from .tracklist_history import TracklistHistoryFrontend

        return pykka.ActorRegistry.get_by_class(TracklistHistoryFrontend)[
            0
        ].proxy()

    def post(self):
        direction = self.get_argument("direction")
        if direction not in ("back", "forward"):
            self.set_status(400)
            self.finish(
                json.dumps({"error": "direction must be 'back' or 'forward'"})
            )
            return
        info = self._get_history_actor().restore(direction).get()
        self.finish(json.dumps(info))

    def options(self):
        self.set_status(204)
        self.finish()
