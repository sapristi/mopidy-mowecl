import { useAppState } from "@/hooks";
import { handleSearchResults } from "@/components/panels/sidePanel/functions";
import { getLogger } from "@/logger";

const log = getLogger("search");

const dedupeByUri = (items) => {
  const seen = new Set();
  const res = [];
  for (const item of items) {
    if (!seen.has(item.uri)) {
      seen.add(item.uri);
      res.push(item);
    }
  }
  return res;
};

// rawSearchResults is a list of SearchResult (one per backend), see
// https://docs.mopidy.com/stable/api/core/#mopidy.core.LibraryController.search
export const normalizeCoreResults = (rawSearchResults) => {
  const collect = (field) =>
    dedupeByUri((rawSearchResults || []).flatMap((r) => r[field] || []));
  return {
    tracks: collect("tracks"),
    artists: collect("artists"),
    albums: collect("albums"),
  };
};

const fetchTidalSearch = async (baseURL, query) => {
  const response = await fetch(
    `${baseURL}/mowecl/tidal_search?` + new URLSearchParams({ query }),
  );
  let data;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    throw new Error(
      (data && data.error) || `Tidal search failed (${response.status})`,
    );
  }
  return {
    tracks: data.tracks || [],
    artists: data.artists || [],
    albums: data.albums || [],
  };
};

const isCurrent = (query, scope) => {
  const search = useAppState.getState().search;
  return Boolean(search) && search.query === query && search.scope === scope;
};

export const runSearch = async ({
  mopidyCli,
  baseURL,
  dispatch,
  query,
  scope,
  searchHistoryLength,
  recordHistory,
}) => {
  const { setSearch, setActivePanel } = useAppState.getState();
  setSearch({ query, scope, status: "loading", error: null, results: null });
  setActivePanel("search");

  let results;
  let raw;
  try {
    if (scope === "tidal") {
      results = await fetchTidalSearch(baseURL, query);
      raw = [{ uri: "tidal:", tracks: results.tracks }];
    } else {
      raw = await mopidyCli.library.search({
        query: { any: [query] },
        ...(scope === "all" ? {} : { uris: [scope + ":"] }),
      });
      results = normalizeCoreResults(raw);
    }
  } catch (error) {
    log.warn("Search failed", query, scope, error);
    if (isCurrent(query, scope)) {
      setSearch({
        query,
        scope,
        status: "error",
        error: (error && error.message) || String(error),
        results: null,
      });
    }
    return;
  }
  log.debug("Search results for", query, scope, results);

  if (!isCurrent(query, scope)) return;
  setSearch({ query, scope, status: "done", error: null, results });
  handleSearchResults(
    dispatch,
    raw || [],
    recordHistory ? searchHistoryLength : 0,
    query,
    scope,
  );
};
