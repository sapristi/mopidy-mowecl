# Search results page — design (short)

## Intent

Searching currently dumps only the matched **tracks** into the library tree
(`search:` node); artists and albums are discarded. We want a dedicated
results page that shows songs, artists and albums separately, with short
previews so sections don't get overly long. Tidal first.

## Goals

- A search opens a new `search` panel with three sections, in this order:
  **Songs, Artists, Albums**.
- Each section shows a preview; a per-section "see more" button expands it in
  place to the full fetched batch ("show less" collapses it back). Paging is
  display-only: one request per search.
- Empty sections are not rendered. A small text at the bottom of the page
  says what was not found (e.g. "No artist found", "No album found"); if all
  three are empty, the page says nothing was found.
- Clean results on Tidal: a new backend endpoint queries Tidal directly.

## Non-goals

- Real server-side paging / infinite scroll.
- Clean results for non-Tidal backends, or for Tidal when scope is "All".
- Changing mopidy-tidal (its search pads tracks with matched artists' top
  tracks and matched albums' tracks; an upstream option could come later).

## Constraints / findings

- mopidy-tidal `tidal_search` (`search.py:_expand_results_tracks`) appends
  top-25 tracks of every matched artist and all tracks of every matched album
  to `tracks`. Not required by Mopidy's `SearchResult` API.
- tidalapi `session.search(query, models, limit=50, offset=0)` returns clean
  separate lists.
- Existing pattern: Tornado handlers in `web_api_extra.py` reach the Tidal
  backend via `get_tidal_backend(core)` and `backend.session`.

## Approaches considered

1. Use Mopidy `library.search` as today, frontend only — works everywhere,
   but Tidal "Songs" contain padding past the real matches.
2. **Chosen:** new `/mowecl/tidal_search` endpoint calling `session.search`
   directly; used when the search scope is Tidal, Mopidy search otherwise.
3. Add an option upstream in mopidy-tidal to disable expansion — cleanest,
   but blocked on an upstream release.

## Decided

- **Endpoint** `GET /mowecl/tidal_search?query=...`: calls
  `backend.session.search(query, models=[Artist, Album, Track], limit=50)`,
  maps results with `mopidy_tidal.full_models_mappers.create_mopidy_artists /
  _albums / _tracks`, and returns
  `{"artists": [...], "albums": [...], "tracks": [...]}` serialized like
  Mopidy models (so the frontend handles one shape for both paths). 503 if
  Tidal backend missing, 400 if no query; CORS headers and `options()` like
  the sibling handlers.
- **Which path:** scope selected = `tidal` → endpoint. Scope "All" or any
  other backend → `mopidy.library.search` (concatenate artists/albums/tracks
  across returned SearchResults, dedupe by uri).
- **Page** (`components/panels/search/`), registered in `App` and `AppSmall`
  as panel `search`:
  - Header: `Search: "<query>" (<scope>)`.
  - Songs: rows with title · artists · album, play-now and add-to-tracklist
    buttons (reuse `PlayNowButton` / `AddToTLButton`). Preview 10.
  - Artists: cards (name, image via `useMopidyImage`, placeholder if none);
    click opens Explore (`setExplore`). Preview 6.
  - Albums: same card as Explore's `AlbumItem` (extract it to share).
    Preview 6.
  - "See more" only shown when a section has more items than its preview.
  - Loading indicator while the request is pending; an error message if it
    fails.
- **State:** last query, scope and results live in the zustand store
  (`useAppState`), so the page survives switching to Explore and back.
- **Navigation back:** a side-panel button (below quick search) opens the
  `search` panel; disabled/hidden until a search has been made.
- **Library tree:** the `search:` root node is kept and still filled with the
  search results as today, but it is no longer expanded on reception, and
  the active panel switches to `search` (not `library`). Search history
  keeps recording `query/scope` entries; activating one re-runs that search
  and opens the results page.

## Left to the builder

- Exact styling/spacing, the icon for the side-panel button.
- How to serialize Mopidy models in Tornado (e.g. `mopidy.models`
  JSON encoder) and the exact tidalapi model imports.
- Tests for the endpoint (mock backend session), following existing tests.
