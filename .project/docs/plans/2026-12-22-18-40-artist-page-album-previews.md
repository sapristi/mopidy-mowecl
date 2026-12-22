# Artist Page Album Previews Plan

**Spec:** `.project/docs/specs/2026-12-22-18-40-artist-page-album-previews-design.md`
**Goal:** Albums and EPs & Singles on the Explore page show 6 items with a
"See more (N)" / "Show less" button, reusing the search page's logic.
**Approach:** Extract the list+button part of `Section` in
`components/panels/search/index.jsx` into a shared `PreviewList` molecule;
use it in both the search page and Explore.

## Constraints

- Preview size 6 for Albums and for EPs & Singles; Top tracks unchanged.
- Button labels exactly `See more (<total count>)` and `Show less`; button
  only shown when items exceed the preview size.
- Collapse arrows (`albumsOpen`, `epOpen`, etc.) and their defaults
  unchanged (EPs collapsed by default).
- Search page behaviour must stay identical.
- Frontend only; JSX; `pnpm lint` clean. Commit messages without
  "Co-Authored-By: Claude". Do not push.

## Risks

- Expanded state leaking across artists: opening another artist must show
  the preview again — `PreviewList` keyed on the artist uri (Task 2 check).
- Explore mixes `epResult` data for the previous artist briefly; existing
  `forCurrent` guard must stay in place (Task 2 check).

## Tasks

### Task 1: Shared PreviewList, used by search page

**Touches:** `mowecl_react/src/components/molecules/PreviewList.jsx` (new),
`mowecl_react/src/components/panels/search/index.jsx`

1. Create `export const PreviewList = ({ items, previewSize, layout,
   renderItem })` holding the `expanded` state, the slice, the two layout
   styles (`"rows"` column flex gap 5; default wrap flex gap 10) and the
   See more / Show less `Button`, exactly as in today's `Section`.
2. Make `Section` in the search page render its title then
   `<PreviewList .../>` with the same props.

**Check:** `pnpm lint` clean in `mowecl_react/`; `Section` no longer holds
state or the button itself. Commit.

### Task 2: Use PreviewList on the Explore page

**Touches:** `mowecl_react/src/components/panels/explore/index.jsx`

1. Add `const ALBUM_PREVIEW_SIZE = 6;`.
2. Inside `{albumsOpen && ...}` replace the flex-wrap div with
   `<PreviewList key={explore.uri} items={albums} previewSize={6}
   renderItem={(album) => <AlbumCard name uri key/>} />`.
3. Same inside `{epOpen && ...}` with `epItems`.

**Check:** `pnpm lint` clean and `pnpm build` succeeds. Reading the code:
Albums and EPs render through `PreviewList` keyed on `explore.uri`, the
`forCurrent` guard is untouched, Top tracks rendering untouched. Commit.
