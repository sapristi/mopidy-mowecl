from types import SimpleNamespace as NS

from mopidy_mowecl.web_api_extra import serialize_tidal_search


def _artist(id_, name):
    return NS(id=id_, name=name)


def test_full_result():
    artist = _artist(1, "Band")
    album = NS(id=10, name="Record", artists=[artist])
    track = NS(id=100, name="Song", artists=[artist], album=album, duration=215)
    result = serialize_tidal_search(
        {"artists": [artist], "albums": [album], "tracks": [track]}
    )

    assert result["artists"] == [
        {"__model__": "Artist", "uri": "tidal:artist:1", "name": "Band"}
    ]
    assert result["albums"] == [
        {
            "__model__": "Album",
            "uri": "tidal:album:10",
            "name": "Record",
            "artists": [
                {"__model__": "Artist", "uri": "tidal:artist:1", "name": "Band"}
            ],
        }
    ]
    assert result["tracks"] == [
        {
            "__model__": "Track",
            "uri": "tidal:track:100",
            "name": "Song",
            "length": 215000,
            "artists": [
                {"__model__": "Artist", "uri": "tidal:artist:1", "name": "Band"}
            ],
            "album": {
                "__model__": "Album",
                "uri": "tidal:album:10",
                "name": "Record",
            },
        }
    ]


def test_track_without_album_or_duration():
    track = NS(id=5, name="Lonely", artists=None, album=None, duration=None)
    result = serialize_tidal_search({"tracks": [track]})
    assert result["tracks"] == [
        {
            "__model__": "Track",
            "uri": "tidal:track:5",
            "name": "Lonely",
            "length": None,
            "artists": [],
            "album": None,
        }
    ]


def test_missing_keys():
    result = serialize_tidal_search({"artists": [_artist(2, "Solo")]})
    assert result["albums"] == []
    assert result["tracks"] == []
    assert result["artists"][0]["uri"] == "tidal:artist:2"
