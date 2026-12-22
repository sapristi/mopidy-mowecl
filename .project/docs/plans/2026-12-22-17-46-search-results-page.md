# Search Results Page Plan

**Spec:** `.project/docs/specs/2026-12-22-17-46-search-results-page-design.md`
**Goal:** Searching opens a dedicated results page with Songs, Artists and
Albums sections (preview + per-section "see more"), backed by a clean Tidal
search endpoint when the search scope is Tidal.
**Approach:** Add a Tornado handler `/mowecl/tidal_search` that calls
tidalapi's `session.search` and returns Mopidy-shaped dicts. In the frontend,
move the search logic into a shared `runSearch` function that stores results
in the zustand store and opens a new `search` panel; keep filling the
library `search:` node (unexpanded) and search history.

## Constraints

- Section order: **Songs, Artists, Albums**. Preview sizes: songs 10,
  artists 6, albums 6. Full batch: up to 50 per type (tidalapi `limit=50`).
- Empty sections are not rendered; a small text at the page bottom lists
  what was not found: "No song found", "No artist found", "No album found".
  If all three are empty, show only "Nothing found for "<query>"".
- Endpoint used only when the selected scope is exactly `tidal`; scope
  `all` or any other backend uses `mopidy.library.search`.
- Endpoint: `GET /mowecl/tidal_search?query=<text>`; 400 when `query`
  missing/empty, 503 when Tidal backend unavailable; CORS headers and
  `options()` identical to `TidalArtistEpSinglesHandler`.
- Response shape: `{"artists": [Artist], "albums": [Album], "tracks":
  [Track]}` where Artist = `{"__model__": "Artist", "uri":
  "tidal:artist:<id>", "name"}`, Album = `{"__model__": "Album", "uri":
  "tidal:album:<id>", "name", "artists": [Artist]}`, Track = `{"__model__":
  "Track", "uri": "tidal:track:<id>", "name", "length": <ms int or null>,
  "artists": [Artist], "album": Album-without-artists or null}`.
- Do not import `tidalapi` or `mopidy_tidal` at module level in
  `mopidy_mowecl` (they are not installed in the tox test envs).
- The library `search:` root node is kept and still filled with results, but
  never auto-expanded on search; the app switches to panel `search`, not
  `library`.
- Python: ruff, line length 80. Frontend: JSX, eslint (`pnpm lint`).
- Leave `scripts/build_and_install.sh` (already modified, uncommitted)
  untouched; never stage it.
- Commit messages must not contain "Co-Authored-By: Claude".

## Risks

- Tidal objects with missing album/artists (e.g. `track.album` None):
  serializer must emit `null`/`[]`, not crash — covered by Task 1 test.
- Stale results: a slow earlier search finishing after a newer one must not
  overwrite it — `runSearch` ignores responses whose query/scope no longer
  match the store (Task 3 check).
- Core search returns one SearchResult per backend, some with missing
  `artists`/`albums`/`tracks` keys: normalizer treats missing as `[]` and
  dedupes by uri (Task 3 check).
- Search history entries must still work after the change: clicking one
  re-runs its search and opens the results page without adding a duplicate
  history entry (Task 5 check).
- AppSmall (small-screen layout) must also render the `search` panel
  (Task 4 check).

## Tasks

### Task 1: Tidal search endpoint

**Touches:** `mopidy_mowecl/web_api_extra.py`, `mopidy_mowecl/__init__.py`,
`tests/test_tidal_search.py` (new)

1. In `web_api_extra.py`, add pure function
   `serialize_tidal_search(api_results: dict) -> dict` that takes the dict
   returned by `session.search` (keys `artists`, `albums`, `tracks`, each a
   list of tidalapi objects with `.id`, `.name`; albums have `.artists`;
   tracks have `.artists`, `.album`, `.duration` in seconds) and returns the
   response shape from Constraints. Missing keys → `[]`; `duration` None →
   `length` None, else `int(duration * 1000)`; `album` None → `null`;
   `artists` None → `[]`.
2. Add `class TidalSearchHandler(tornado.web.RequestHandler)` following
   `TidalArtistEpSinglesHandler` (same headers, `initialize(config, core)`,
   `get_tidal_backend`, `options`). `get()`: 503 JSON error if no backend,
   400 if `query` missing/empty; import `Artist, Album, Track` from
   `tidalapi` inside `get()`, call
   `backend.session.search(query, models=[Artist, Album, Track], limit=50)`,
   respond with `json.dumps(serialize_tidal_search(results))`. On exception:
   log a warning and respond 502 with `{"error": "<message>"}`.
3. Register `("/tidal_search", TidalSearchHandler, {"config": config,
   "core": core})` in `__init__.py` next to `/tidal_artist_ep_singles`, and
   add it to the import list.
4. Write `tests/test_tidal_search.py` testing `serialize_tidal_search` with
   `types.SimpleNamespace` objects: a full result (check uris, names,
   nesting, `length` in ms), a track with `album=None` and `duration=None`,
   and an input missing the `albums` key.

**Check:** from repo root, `uv run pytest tests -q` passes (all existing
tests plus the new ones), and `uv run pre-commit run --files
mopidy_mowecl/web_api_extra.py mopidy_mowecl/__init__.py
tests/test_tidal_search.py` is clean. Commit.

### Task 2: Search state in the store

**Touches:** `mowecl_react/src/hooks.js`

1. Add to `useAppState`: `search: null` (shape `{query, scope, status:
   "loading" | "done" | "error", error, results: {tracks, artists,
   albums}}`), `setSearch: (search) => set({ search })`.

**Check:** `pnpm lint` (in `mowecl_react/`) is clean. (Committed with
Task 3.)

### Task 3: Shared `runSearch` and library-tree behaviour

**Touches:** `mowecl_react/src/components/panels/search/runSearch.js`
(new), `mowecl_react/src/components/panels/sidePanel/functions.js`,
`mowecl_react/src/components/panels/sidePanel/SearchInput.jsx`

1. In `runSearch.js`, export
   `normalizeCoreResults(rawSearchResults) -> {tracks, artists, albums}`:
   concatenate each field over all SearchResults (missing → `[]`), dedupe by
   `uri` keeping first occurrence.
2. Export `async runSearch({ mopidyCli, baseURL, dispatch, query, scope,
   searchHistoryLength, recordHistory })`:
   - `useAppState.getState().setSearch({query, scope, status: "loading",
     results: null})` and `setActivePanel("search")`.
   - If `scope === "tidal"`: `fetch(`${baseURL}/mowecl/tidal_search?` +
     URLSearchParams({query}))`, parse JSON; results = that object; raw
     results for the library tree = `[{uri: "tidal:", tracks:
     results.tracks}]`.
   - Else: `mopidyCli.library.search({query: {any: [query]}, ...(scope ===
     "all" ? {} : {uris: [scope + ":"]})})`; results =
     `normalizeCoreResults(raw)`.
   - Before writing results, read the store: if `search.query !== query ||
     search.scope !== scope`, drop the response. Otherwise set `status:
     "done"` with results, or `status: "error"` with the message on failure.
   - Call `handleSearchResults(dispatch, raw, recordHistory ?
     searchHistoryLength : 0, query, scope)` to fill the library tree.
3. In `sidePanel/functions.js` `handleSearchResults`: remove the
   `LIBRARY_SET_EXPANDED` dispatch on `["search:"]` and the
   `setActivePanel` parameter/call. History entries become
   `{name: query + "/" + scope, uri: query + "/" + scope, type:
   "search_history_entry", query, scope}`.
4. In `SearchInput.jsx`, `triggerSearch` calls `runSearch({...,
   recordHistory: true})` (baseURL from `useMopidyURL()`), then
   `closePopover()`. Remove the direct `library.search` call.

**Check:** `pnpm lint` clean. In `pnpm dev` against a running Mopidy with
Tidal: search with scope Tidal → network tab shows one request to
`/mowecl/tidal_search`, and the Library panel's "Search results" node is
filled but collapsed. Type two searches quickly → page shows the second
one. Search with scope All → no `tidal_search` request. Commit Tasks 2–3.

### Task 4: Search results panel

**Touches:** `mowecl_react/src/components/panels/search/index.jsx` (new),
`mowecl_react/src/components/panels/explore/index.jsx`,
`mowecl_react/src/components/molecules/AlbumCard.jsx` (new),
`mowecl_react/src/App.jsx`

1. Move `AlbumItem` from `explore/index.jsx` into
   `components/molecules/AlbumCard.jsx` as exported `AlbumCard({name,
   uri})`; Explore imports it (rename usages).
2. `search/index.jsx` exports `SearchPanel`, reading `search` from
   `useAppState`. Renders inside `<Paper sx={{padding: "30px"}}>`:
   - No search → "No search yet". `loading` → `CircularProgress`. `error` →
     the error text.
   - Header `Typography variant="h4"`: `Search: "<query>" (<scope>)`.
   - Sections in order Songs, Artists, Albums; each rendered only when
     non-empty, with title (`h5`) and a "See more"/"Show less" `Button`
     shown only when items exceed the preview size (10/6/6). Expanded
     state per section in local `useState`, reset when query/scope change.
   - Songs: rows (flex, like Explore's `TrackItem`) showing `name · artist
     names joined by ", " · album name`, with `PlayNowButton` and
     `AddToTLButton` given `{name, uri, type: "track"}`.
   - Artists: flex-wrap cards (width 150) with image from
     `useMopidyImage(uri)` (no image → `PersonIcon` placeholder) and name;
     clicking calls `useAppState.getState().setExplore({uri, name})`.
   - Albums: flex-wrap of `AlbumCard`.
   - Footer: small `Typography variant="caption"` listing the
     not-found messages from Constraints, joined by " · ".
3. In `App.jsx`, add `.on("search", <SearchPanel />)` to both `App` and
   `AppSmall` matchers.

**Check:** `pnpm lint` clean. In `pnpm dev`: a Tidal search for an artist
name shows Songs (10 rows), Artists (6), Albums (6) in that order; "See
more" expands each to its full count and "Show less" collapses it; clicking
an artist opens Explore. A search matching only songs hides Artists and
Albums and shows "No artist found · No album found" at the bottom. Enable
small-screen mode in settings and repeat one search → the panel renders.
Commit.

### Task 5: Navigation back and search history

**Touches:** `mowecl_react/src/components/panels/sidePanel/index.jsx`,
`mowecl_react/src/components/panels/library/functions.js`

1. In the side panel's panel button group, after the Explore button, add a
   "Search results panel" button (MUI `ManageSearchIcon`) calling
   `setActivePanel("search")`, coloured with `getButtonColor("search")`,
   `disabled` while `useAppState` `search` is null (same pattern as
   `hasExplore`).
2. In `library/functions.js` `toggleNode`, handle `node.type ===
   "search_history_entry"` before the existing early return on children:
   call `runSearch({mopidyCli: mopidy, baseURL, dispatch, query: node.query,
   scope: node.scope, recordHistory: false})` and return without toggling.
   Add a trailing `baseURL` parameter to `toggleNode` and pass
   `useMopidyURL()` from each caller (find them with
   `grep -rn toggleNode mowecl_react/src`).

**Check:** `pnpm lint` clean, and `cd mowecl_react && pnpm build` succeeds.
In `pnpm dev`: button disabled before the first search, enabled after; go
to Explore then click it → results come back without a new request. In
Library > Search history, click an entry → results page opens for that
query, and the history list has no new duplicate entry. Commit.
