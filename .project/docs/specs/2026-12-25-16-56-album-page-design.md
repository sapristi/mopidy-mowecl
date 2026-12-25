# Album page — design (short)

## Intent

Album cards (search results, artist page Albums and EPs & Singles) only
have play/add buttons; artists cards open the artist page but albums open
nothing. Users want to click an album and see it, mirroring artists.

## Goals

- Clicking the cover or title of any `AlbumCard` opens a new `album` panel
  for that album. The card's play/add buttons keep working without opening
  the page.
- Album page: cover, album title, release year (if known), artist name(s)
  (clicking one opens Explore for that artist), "Play" (play album now) and
  "Add" (add album to tracklist) buttons, then all tracks as numbered rows
  (track number, title, duration m:ss, play/add buttons). No preview limit.
- Last opened album is remembered; a side-panel button next to Explore and
  Search results reopens it, disabled until an album has been opened.
- Works for any backend.

## Non-goals

- Album names in search song rows stay plain text.
- Backend changes.

## Approaches

1. **Chosen:** dedicated album page (new panel), like the artist page.
2. Expand album card in place to show tracks — cramped in a card grid.
3. Jump to the album in the Library tree — no new UI, but leaves the page.

## Decided

- Data: one `mopidy.library.lookup({uris: [albumUri]})`; tracks come from
  `result[albumUri]`, sorted by `disc_no` then `track_no`; header data (year
  from `album.date`, artists from `album.artists`, falling back to the first
  track's `artists`) from the tracks' `album`.
- Store: `album` + `setAlbum(item)` in `useAppState`, `setAlbum` also sets
  `activePanelName: "album"` (same pattern as `setExplore`).
- Panel registered in `App` and `AppSmall`.

## Left to the builder

- Side-panel icon choice, exact styling.
