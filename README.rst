****************************
Mopidy-Mowecl
****************************

.. image:: https://img.shields.io/pypi/v/Mopidy-Mowecl
    :target: https://pypi.org/project/Mopidy-Mowecl/
    :alt: Latest PyPI version

Web client providing a clean and ergonomic interface to Mopidy.

Presentation
============

- Dual panel library / tracklist
- Library / playlists / search results displayed as a single tree view
- Reorder tracklist with drag and drop
- Uses the bookmarks_ extension
- Configurable hotkeys for playback and volume control
- Basic color theming
- Both global and per-client configuration

.. image:: https://mopidy.com/media/ext/mowecl.png
   :target: https://mopidy.com/media/ext/mowecl.png
   :alt: Preview
   :width: 700px

.. _bookmarks: https://github.com/sapristi/mopidy-bookmarks

Implementation
..............

Mopidy-Mowecl is written in Javascript, and is built upon React, Redux and Material-ui.


Installation
============

Depending on your setup, install either by running::

    # When mopidy was installed with pip
    python3 -m pip install Mopidy-Mowecl

or::

    # When mopidy was installed as a package or pip using sudo
    sudo python3 -m pip install Mopidy-Mowecl


Configuration
=============

Mowecl can both be configured in-app, and through the mopidy configuration file. Values set in the configuration files will act as default values for the clients, that can then override theme as they wish (clients configuration is stored in the browser data).

Here is are the available settings (and default values) of Mowecl in the Mopidy configuration file::

    [mowecl]
    enabled = true

    # generic config
    seek_update_interval = 500
    search_history_length = 10
    ## set to true for touch_screens
    disable_dnd = false
    small_screen = false

    # theme config
    ## light or dark
    theme_type = light
    background_color = #fdf6e3
    text_color = #002b36
    primary_color = #268bd2

    # Hotkeys, use web config to find the right parameters
    key_play_pause = space+Control
    key_next_track = ArrowRight
    key_previous_track =
    key_rewind_track = ArrowLeft
    key_volume_up = ArrowUp
    key_volume_down = ArrowDown


Theming
.......

Basic theming is available in the configuration, with the following options:

- Background color
- Text color
- Highlight color

For example, you can use the following settings:

+------------------+-----------------------+----------------------+
|                  | `Solarized`_ (light)  | `Blueberry`_ (dark)  |
+==================+=======================+======================+
| Background color | #fdf6e3               | #232937              |
+------------------+-----------------------+----------------------+
| Text color       | #002b36               | #7390aa              |
+------------------+-----------------------+----------------------+
| Highlight color  | #268bd2               | #27e8a7              |
+------------------+-----------------------+----------------------+

.. _Blueberry: https://github.com/peymanslh/vscode-blueberry-dark-theme
.. _Solarized: https://en.wikipedia.org/wiki/Solarized_(color_scheme)


Building
=======================================

Mowecl is a React application served by a python app. Building the application thus requires tools from both the javascript and the python ecosystem.

Requirements
.......................................

- The `pnpm` program
- The `pdm` python package

Steps
.......................................

From the root of Mowecl directory, running the following commands will build the web application,, and then build the mowecl python package in the `dist` folder.

.. code-block:: bash

    cd mowecl_react
    pnpm install
    pnpm build
    cd ..
    pdm build

You can then install the built package with pip, e.g.
::

    pip3 install dist/Mopidy_Mowecl-X.X.X-py3-none-any.whl

Development
.......................................

To run Mowecl in develop mode, do the following:

.. code-block:: bash

    cd mowecl_react
    pnpm install
    pnpm dev

Changelog
=======================================

Unreleased
........................................

- tracklist history: undo/redo also restores the current track and position (paused)
- artist page: get artist info from TheAudioDB (or Wikipedia if missing) instead of MusicBrainz
- artist page: links to Wikipedia and Bandcamp

v0.7.1
........................................

- disable Last.fm integration (the Last.fm API now requires a pro subscription)
- easier to follow drag and drop in the tracklist
- update frontend dependencies

v0.7.0
........................................

Compatibility:

- compatible with Mopidy 4 (Mopidy 3 still supported)
- compatible with Pykka 4.5
- requires Mopidy-Bookmarks >= 0.2.0

Features:

- tracklist history with undo/redo
- tidal favorite artist markers
- EPs & Singles section in the Tidal explore view
- keep library and favorites on short websocket reconnections (<10s)
- frontend logging (log level configurable), websocket diagnostics
- upgrade to React 19 and newer frontend dependencies

Fixes:

- fix explore panel display issues
- fix popup closing in tracklist
- fix Tidal endpoints with Pykka 4.5
- show all Tidal favorite artists (was limited to 50)
- don't save empty tracklists in tracklist history
- fix notification permission request loop
- fix panel remount on websocket reconnect
- fix base url and undue refresh
- fix Wikidata/Wikipedia error handling in artist data

Internal:

- build with uv + hatchling (version from git tags via hatch-vcs)
- lint with ruff and pre-commit

v0.6.1
........................................
Features:
- better tidal integration ( artist page, lastfm & musicbrainz data)
- add "play shuffled" option for playlists


v0.5.1
........................................

Features:

- display album image
- playback notifications
- Tidal integration:
   - explore artist
   - add_to_playlist feature

Fixes:

- fix search
- misc ui fixes and improvements

v0.5.0
........................................

- small ui fixes
- tracklist item template
- some tidal integration (explore given artist) - more to come !


v0.4.3
........................................

- fix release

v0.4.2
........................................

Note: release file on pypi is bugged, do not install this version from pypi !

- update javascript dependancies


v0.4.0
........................................

- Favorites
- repeat/single/random playback buttons
- Option to disable drag'n drop (usefull for touch screens)
- Small screen option (single panel, smaller buttons). Far from perfect but better than nothing.
- Many performance optimizations

v0.3.6
........................................

- Use `mopidy-bookmarks`_ extension
- Confirm dialog for playlist delete and overwrite
- Some UI improvements

.. _mopidy-bookmarks: https://github.com/sapristi/mopidy-bookmarks

v0.3.5
........................................

- Parse configuration from mopidy
- Add uri button
- Fix volume increase/decrease

v0.3.4
........................................

- Configurable hotkeys for playback and volume control
- Some performance improvements


v0.3.3
........................................

- Color theming


v0.3.2
........................................

- Global hotkeys: space for play/pause
- Display track length in tracklist
- Light/dark theme
- New version notification


v0.3.1
........................................

- Search history
- Highlight of hovered library / tracklist item
- Some fixes


v0.2.0
........................................

- Initial release.



PROJECT resources
=================

- `Mopidy extension page <https://mopidy.com/ext/mowecl>`_
- `Source code <https://github.com/sapristi/mopidy-mowecl>`_
- `Issue tracker <https://github.com/sapristi/mopidy-mowecl/issues>`_


Credits
=======

- Original author: `Mathias Millet <https://github.com/sapristi>`__
- Current maintainer: `Mathias Millet <https://github.com/sapristi>`__
- `Contributors <https://github.com/sapristi/mopidy-mowecl/graphs/contributors>`_
