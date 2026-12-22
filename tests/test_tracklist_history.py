from types import SimpleNamespace

import pytest
from mopidy import core

from mopidy_mowecl.tracklist_history import TracklistHistoryFrontend


class _Done:
    def __init__(self, value=None):
        self._value = value

    def get(self):
        return self._value


class FakeTracklist:
    def __init__(self):
        self._next_tlid = 1
        self.tl_tracks = []
        self.unavailable = set()

    @property
    def uris(self):
        return [t.track.uri for t in self.tl_tracks]

    @uris.setter
    def uris(self, uris):
        self.tl_tracks = []
        for uri in uris:
            self.tl_tracks.append(
                SimpleNamespace(
                    tlid=self._next_tlid, track=SimpleNamespace(uri=uri)
                )
            )
            self._next_tlid += 1

    def get_tl_tracks(self):
        return _Done(self.tl_tracks)

    def index(self, tl_track):
        if tl_track in self.tl_tracks:
            return _Done(self.tl_tracks.index(tl_track))
        return _Done(None)

    def clear(self):
        self.uris = []
        return _Done()

    def add(self, uris):
        self.uris = [u for u in uris if u not in self.unavailable]
        return _Done(self.tl_tracks)


class FakePlayback:
    def __init__(self):
        self.state = "stopped"
        self.tl_track = None
        self.position = 0
        self.calls = []

    def get_state(self):
        return _Done(self.state)

    def get_current_tl_track(self):
        return _Done(self.tl_track)

    def get_time_position(self):
        return _Done(self.position)

    def play(self, tlid):
        self.calls.append(("play", tlid))
        return _Done()

    def pause(self):
        self.calls.append(("pause",))
        return _Done()

    def seek(self, time_position):
        self.calls.append(("seek", time_position))
        return _Done(True)


@pytest.fixture
def frontend():
    fake_core = SimpleNamespace(
        tracklist=FakeTracklist(), playback=FakePlayback()
    )
    config = {"mowecl": {"tracklist_history_size": 10}}
    actor_ref = TracklistHistoryFrontend.start(config, fake_core)
    yield actor_ref.proxy(), fake_core
    actor_ref.stop()


def test_is_core_listener():
    assert issubclass(TracklistHistoryFrontend, core.CoreListener)


def test_undo_redo(frontend):
    proxy, fake_core = frontend
    for uris in (["a"], ["a", "b"]):
        fake_core.tracklist.uris = uris
        proxy.tracklist_changed().get()

    assert proxy.get_info().get() == {"can_undo": True, "can_redo": False}

    proxy.restore("back").get()
    assert fake_core.tracklist.uris == ["a"]

    proxy.restore("forward").get()
    assert fake_core.tracklist.uris == ["a", "b"]


def _set(proxy, fake_core, uris):
    fake_core.tracklist.uris = list(uris)
    proxy.tracklist_changed().get()


def test_empty_tracklist_not_saved(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a"])
    _set(proxy, fake_core, [])

    assert proxy.get_info().get() == {"can_undo": False, "can_redo": False}


def test_clear_then_same_tracklist_not_duplicated(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["x"])
    _set(proxy, fake_core, ["a"])
    _set(proxy, fake_core, [])
    _set(proxy, fake_core, ["a"])

    proxy.restore("back").get()
    assert fake_core.tracklist.uris == ["x"]
    assert proxy.get_info().get() == {"can_undo": False, "can_redo": True}


def test_same_tracklist_not_duplicated(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a"])
    _set(proxy, fake_core, ["a"])

    assert proxy.get_info().get() == {"can_undo": False, "can_redo": False}


def _play(proxy, fake_core, index, position):
    """Simulate a track being played, with its position sampled."""
    fake_core.playback.state = "playing"
    fake_core.playback.tl_track = fake_core.tracklist.tl_tracks[index]
    fake_core.playback.position = position
    proxy.periodic_sample().get()


def _start_restored(proxy, fake_core, index):
    """Check the track started by a restore, and simulate its start."""
    tl_track = fake_core.tracklist.tl_tracks[index]
    # neither pause nor seek before the track has started
    assert fake_core.playback.calls == [("play", tl_track.tlid)]
    fake_core.playback.calls.clear()
    proxy.track_playback_started(tl_track=tl_track).get()


def test_restore_paused_at_saved_position(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a", "b"])
    _play(proxy, fake_core, 1, 5000)
    _set(proxy, fake_core, ["c"])
    _play(proxy, fake_core, 0, 7000)

    proxy.restore("back").get()
    _start_restored(proxy, fake_core, 1)
    assert fake_core.playback.calls == [("pause",), ("seek", 5000)]

    # tracks started afterwards are left alone
    fake_core.playback.calls.clear()
    tl_track = fake_core.tracklist.tl_tracks[0]
    proxy.track_playback_started(tl_track=tl_track).get()
    assert fake_core.playback.calls == []


def test_restore_keeps_live_position_of_common_track(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a", "b"])
    _play(proxy, fake_core, 0, 1000)
    _set(proxy, fake_core, ["a", "b", "c"])
    _play(proxy, fake_core, 1, 9000)

    proxy.restore("back").get()
    _start_restored(proxy, fake_core, 1)
    assert fake_core.playback.calls == [("pause",), ("seek", 9000)]


def test_restore_never_played(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a"])
    _set(proxy, fake_core, ["b"])

    proxy.restore("back").get()
    assert fake_core.tracklist.uris == ["a"]
    assert fake_core.playback.calls == []


def test_position_of_unnotified_tracklist_not_saved(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a"])
    _play(proxy, fake_core, 0, 5000)
    # tracklist replaced, but tracklist_changed not received yet
    fake_core.tracklist.uris = ["b"]
    _play(proxy, fake_core, 0, 100)
    proxy.tracklist_changed().get()

    proxy.restore("back").get()
    _start_restored(proxy, fake_core, 0)
    assert fake_core.playback.calls == [("pause",), ("seek", 5000)]


def test_restore_with_unavailable_track(frontend):
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a", "b", "c"])
    _play(proxy, fake_core, 2, 5000)
    _set(proxy, fake_core, ["d"])
    fake_core.tracklist.unavailable = {"a"}

    proxy.restore("back").get()
    _start_restored(proxy, fake_core, 1)
    assert fake_core.playback.calls == [("pause",), ("seek", 5000)]

    # redo is still possible
    proxy.tracklist_changed().get()
    assert proxy.get_info().get() == {"can_undo": False, "can_redo": True}


def test_restored_track_not_playable(frontend):
    """Mopidy skips to the next track: pause it, without seeking."""
    proxy, fake_core = frontend
    _set(proxy, fake_core, ["a", "b"])
    _play(proxy, fake_core, 0, 5000)
    _set(proxy, fake_core, ["c"])

    proxy.restore("back").get()
    fake_core.playback.calls.clear()
    tl_track = fake_core.tracklist.tl_tracks[1]
    proxy.track_playback_started(tl_track=tl_track).get()
    assert fake_core.playback.calls == [("pause",)]
