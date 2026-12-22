# Artist page album previews — design (short)

## Intent

The artist (Explore) page lists every album and every EP/single at once;
for prolific artists this is a long wall of cards. Same goal as the search
results page: previews to avoid overly long sections.

## Goals

- Albums section: show the first 6, then "See more (N)" / "Show less".
- EPs & Singles section: same, preview 6; stays collapsed by default.
- Existing collapse arrows on all sections are kept unchanged.
- Top tracks unchanged (only 10).
- Expanded state resets to the preview when another artist is opened.

## Non-goals

- Backend changes; changing what data is fetched.

## Approaches

1. **Chosen:** extract the search page's preview/see-more logic into a
   shared molecule used by both pages, keep the collapse arrows.
2. Replace the arrows with "See more" only — rejected: removes the ability
   to hide a section.

## Decided

- Shared component `PreviewList({items, previewSize, layout, renderItem})`
  in `mowecl_react/src/components/molecules/PreviewList.jsx` (list + button,
  no title); the search page's `Section` uses it, behaviour unchanged.
- Explore uses `PreviewList` inside its existing `albumsOpen` / `epOpen`
  blocks with preview 6, keyed on the artist uri to reset on artist change.

## Left to the builder

- Nothing significant.
