# TODO

## T-001 — Drop pykka <4.5 `_actor` fallback
created: 2026-11-07 22:23

pykka 4.5.0 renamed `ActorRef._actor` to `ActorRef._actor_weakref` (a weakref; versions 3.0–4.4.1
still use `_actor`). `_get_actor()` in `mopidy_mowecl/web_api_extra.py` handles both so mowecl
keeps working with `Pykka >= 2.0.1` (decided to keep that floor for now).

When ready to drop old pykka: remove the `_actor` fallback in `_get_actor`, bump `Pykka >= 4.5`
in `pyproject.toml`, and update `tox.ini` (the `mopidy3` env pins `Pykka>=2.0.1,<4`; `mopidy4`
pins `Pykka>=4.1`). Mopidy 3.4.2 itself only requires `Pykka >= 2.0.1`.
