import logging
import pathlib
import re

try:
    from importlib.metadata import PackageNotFoundError, version
except ImportError:
    from importlib_metadata import PackageNotFoundError, version  # type: ignore

from mopidy import config, ext
from tornado.web import StaticFileHandler

from .file_server import FileServer
from .misc_utils import (  # LastFMWrapper: disabled, see below
    MusicBrainzWrapper,
)
from .web_api_extra import (
    AddToPlaylistRequestHandler,
    FavoriteArtistsCache,
    # GetLastFMData,  # LastFM disabled
    GetMusicBrainzData,
    TidalArtistEpSinglesHandler,
    TidalFavoriteArtistHandler,
    TidalFavoriteArtistsHandler,
    TidalSearchHandler,
    TracklistHistoryHandler,
    TracklistHistoryRestoreHandler,
)

try:
    __version__ = version("Mopidy-Mowecl")
except PackageNotFoundError:
    # Package not installed (e.g. running from source without install).
    __version__ = "0.0.0"

logger = logging.getLogger(__name__)


class ConfigColor(config.String):
    def deserialize(self, value):
        value = super().deserialize(value)
        if not re.fullmatch("#[0-9A-Fa-f]{6}", value):
            raise ValueError(
                f"Colors must be in the #AAAAAA format; {value} is not"
            )
        return value


class Extension(ext.Extension):
    dist_name = "Mopidy-Mowecl"
    ext_name = "mowecl"
    version = __version__

    def get_default_config(self):
        return config.read(pathlib.Path(__file__).parent / "ext.conf")

    def get_config_schema(self):
        schema = super().get_config_schema()
        schema["theme_type"] = config.String(
            optional=True, choices=["light", "dark"]
        )
        schema["background_color"] = ConfigColor(optional=True)
        schema["text_color"] = ConfigColor(optional=True)
        schema["primary_color"] = ConfigColor(optional=True)
        schema["seek_update_interval"] = config.Integer()
        schema["search_history_length"] = config.Integer()
        schema["disable_dnd"] = config.Boolean()
        schema["small_screen"] = config.Boolean()
        schema["tracklist_history_size"] = config.Integer()

        schema["key_play_pause"] = config.String(optional=True)
        schema["key_next_track"] = config.String(optional=True)
        schema["key_previous_track"] = config.String(optional=True)
        schema["key_rewind_track"] = config.String(optional=True)
        schema["key_volume_up"] = config.String(optional=True)
        schema["key_volume_down"] = config.String(optional=True)

        # LastFM disabled (API requires a pro subscription); keys kept so
        # existing configs stay valid.
        schema["lastfm_api_key"] = config.String(optional=True)
        schema["lastfm_api_secret"] = config.String(optional=True)

        schema["dev_static_path"] = config.String(optional=True)
        return schema

    def setup(self, registry):
        logger.info(f"Mowecl Version: {self.version}")
        from .tracklist_history import TracklistHistoryFrontend

        registry.add("frontend", TracklistHistoryFrontend)
        registry.add(
            "http:app",
            {"name": self.ext_name, "factory": self.factory},
        )

    def factory(self, config, core):
        if config["mowecl"]["dev_static_path"]:
            root = pathlib.Path(config["mowecl"]["dev_static_path"])
        else:
            root = pathlib.Path(__file__).parent / "static"

        logger.info(f"Serving files from '{root}'")
        server_params = {
            "path": root,
            "config": config,
            "mowecl_version": self.version,
        }
        # LastFM disabled: the API now requires a pro subscription.
        # last_fm_wrapper = LastFMWrapper(
        #     api_key=config["mowecl"]["lastfm_api_key"],
        #     api_secret=config["mowecl"]["lastfm_api_secret"],
        # )
        musicbrainz_wrapper = MusicBrainzWrapper()
        tidal_params = {
            "config": config,
            "core": core,
            "favorites_cache": FavoriteArtistsCache(),
        }

        return [
            (
                "/add_to_playlist",
                AddToPlaylistRequestHandler,
                tidal_params,
            ),
            (
                "/tidal_favorite_artist",
                TidalFavoriteArtistHandler,
                tidal_params,
            ),
            (
                "/tidal_favorite_artists",
                TidalFavoriteArtistsHandler,
                tidal_params,
            ),
            (
                "/tidal_artist_ep_singles",
                TidalArtistEpSinglesHandler,
                tidal_params,
            ),
            (
                "/tidal_search",
                TidalSearchHandler,
                tidal_params,
            ),
            # LastFM disabled: the API now requires a pro subscription.
            # (
            #     "/get_lastfm_artist_data",
            #     GetLastFMData,
            #     {"last_fm_wrapper": last_fm_wrapper},
            # ),
            (
                "/get_musicbrainz_artist_data",
                GetMusicBrainzData,
                {"musicbrainz_wrapper": musicbrainz_wrapper},
            ),
            ("/tracklist_history", TracklistHistoryHandler, {}),
            ("/tracklist_history_restore", TracklistHistoryRestoreHandler, {}),
            (r"/(index.html)", server_params),
            (r"/", FileServer, server_params),
            (r"/(.*)", StaticFileHandler, {"path": root}),
        ]
