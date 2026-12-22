from __future__ import annotations

import contextlib
import logging
import threading
import time
from dataclasses import dataclass

import pykka
from mopidy import core

logger = logging.getLogger(__name__)

SAMPLE_PERIOD_S = 1.0
# How long after a restore a starting track is still considered to be the one
# started by the restore (streaming backends can be slow to start).
RESTORE_START_TIMEOUT_S = 15.0


@dataclass
class HistoryEntry:
    uris: list
    # last known playback position; index is None if nothing was played
    index: int | None = None
    position: int = 0


@dataclass
class PendingStart:
    """Track started by a restore, to pause and seek once it has started."""

    tlid: int
    position: int
    deadline: float


class TracklistHistoryFrontend(pykka.ThreadingActor, core.CoreListener):
    def __init__(self, config, core):
        super().__init__()
        self.core = core
        self._max_size = config["mowecl"]["tracklist_history_size"]
        self._history = []
        self._cursor = -1
        self._pending_start = None
        self._timer = None

    def on_start(self):
        self._schedule_sample()

    def on_stop(self):
        if self._timer:
            self._timer.cancel()

    def _get_info(self):
        return {
            "can_undo": self._cursor > 0,
            "can_redo": self._cursor < len(self._history) - 1,
        }

    # Playback position sampling: when tracklist_changed is received, the
    # position in the previous tracklist is already lost, so it has to be
    # recorded beforehand.

    def _schedule_sample(self):
        self._timer = threading.Timer(SAMPLE_PERIOD_S, self._request_sample)
        self._timer.daemon = True
        self._timer.start()

    def _request_sample(self):
        # runs in the timer thread
        with contextlib.suppress(pykka.ActorDeadError):
            self.actor_ref.proxy().periodic_sample()

    def periodic_sample(self):
        try:
            self._sample()
        except pykka.ActorDeadError:
            return  # mopidy is shutting down
        except Exception:
            logger.exception("Could not read the playback position")
        self._schedule_sample()

    def _sample(self):
        """Save the playback position in the current history entry.

        Returns the (uri, position) being played, or None.
        """
        # the position is not meaningful until the restored track has started
        if self._cursor < 0 or self._get_pending_start():
            return None
        # (PlaybackState is a string, but its location depends on the version)
        if self.core.playback.get_state().get() == "stopped":
            return None
        tl_track = self.core.playback.get_current_tl_track().get()
        if tl_track is None:
            return None
        index = self.core.tracklist.index(tl_track=tl_track).get()
        position = self.core.playback.get_time_position().get()
        uri = tl_track.track.uri

        entry = self._history[self._cursor]
        # The tracklist may have changed without us having been notified yet:
        # only save positions that are consistent with the entry.
        if (
            index is not None
            and index < len(entry.uris)
            and entry.uris[index] == uri
        ):
            entry.index = index
            entry.position = position
        return uri, position

    def tracklist_changed(self):
        tl_tracks = self.core.tracklist.get_tl_tracks().get()
        uris = [t.track.uri for t in tl_tracks]

        # Skip cleared tracklists: they are usually a transient state before
        # new tracks are added, and saving them would defeat deduplication
        # (e.g. [a] -> [] -> [a] would record [a] twice).
        if not uris:
            return

        # Also covers the events triggered by restore(), which are handled
        # after it returns.
        if self._cursor >= 0 and uris == self._history[self._cursor].uris:
            return

        # Truncate forward history
        self._history = self._history[: self._cursor + 1]
        self._history.append(HistoryEntry(uris))
        self._cursor = len(self._history) - 1

        # Enforce max size
        if len(self._history) > self._max_size:
            overflow = len(self._history) - self._max_size
            self._history = self._history[overflow:]
            self._cursor -= overflow

    def get_info(self):
        return self._get_info()

    def restore(self, direction):
        """Restore the previous / next tracklist, paused at its last position.

        If the track being played is also in the restored tracklist, its
        current position is kept.
        """
        if direction == "back" and self._cursor > 0:
            step = -1
        elif direction == "forward" and self._cursor < len(self._history) - 1:
            step = 1
        else:
            return self._get_info()

        playing = self._sample()
        self._cursor += step
        entry = self._history[self._cursor]
        if playing and playing[0] in entry.uris:
            uri, entry.position = playing
            if entry.index is None or entry.uris[entry.index] != uri:
                entry.index = entry.uris.index(uri)

        self._pending_start = None
        self.core.tracklist.clear().get()
        tl_tracks = self.core.tracklist.add(uris=entry.uris).get()
        if tl_tracks:
            self._start_paused(entry, tl_tracks)
        return self._get_info()

    def _start_paused(self, entry, tl_tracks):
        restored_uris = [t.track.uri for t in tl_tracks]
        if restored_uris != entry.uris:
            # Some tracks are not available anymore: update the entry, so that
            # this is not seen as a new tracklist.
            logger.warning("Some tracks could not be restored")
            if entry.index is not None:
                uri = entry.uris[entry.index]
                entry.index = (
                    restored_uris.index(uri) if uri in restored_uris else None
                )
            entry.uris = restored_uris

        if entry.index is None:
            return
        # Mopidy starts tracks asynchronously, and can neither pause nor seek
        # before that: see track_playback_started.
        tlid = tl_tracks[entry.index].tlid
        self._pending_start = PendingStart(
            tlid=tlid,
            position=entry.position,
            deadline=time.monotonic() + RESTORE_START_TIMEOUT_S,
        )
        self.core.playback.play(tlid=tlid).get()

    def _get_pending_start(self):
        pending = self._pending_start
        if pending and time.monotonic() > pending.deadline:
            self._pending_start = pending = None
        return pending

    def track_playback_started(self, tl_track):
        pending = self._get_pending_start()
        if not pending:
            return
        self._pending_start = None
        self.core.playback.pause().get()
        # another track is started when the restored one is not playable
        if tl_track.tlid == pending.tlid and pending.position:
            self.core.playback.seek(time_position=pending.position).get()
