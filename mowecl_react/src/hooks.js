import { useEffect, useRef, useState } from "react";
import { useSelector } from "react-redux";
import { create } from "zustand";
import { buildMopidyUrl } from "@/utils";
import { getLogger } from "@/logger";

const log = getLogger("trace-update");

export function useTraceUpdate(props) {
  const prev = useRef(props);
  useEffect(() => {
    const changedProps = Object.entries(props).reduce((ps, [k, v]) => {
      if (prev.current[k] !== v) {
        ps[k] = [prev.current[k], v];
      }
      return ps;
    }, {});
    if (Object.keys(changedProps).length > 0) {
      log.debug("Changed props:", changedProps);
    }
    prev.current = props;
  });
}

export const useMenuAnchor = () => {
  const [anchorEl, setanchorEl] = useState(null);

  const toggleMenu = (event) => {
    const target = event.target;
    setanchorEl(anchorEl ? null : target);
  };
  const closeMenu = () => {
    setanchorEl(null);
  };

  const open = Boolean(anchorEl);
  return { toggleMenu, menuProps: { onClose: closeMenu, anchorEl, open } };
};

export const useAppState = create((set) => ({
  activePanelName: "library",
  explore: null,
  favoriteArtistIds: new Set(),
  setState: set,
  setActivePanel: (value) => set({ activePanelName: value }),
  setExplore: (item) => set({ activePanelName: "explore", explore: item }),
  // {uri, name} of the last opened album
  album: null,
  setAlbum: (item) => set({ activePanelName: "album", album: item }),
  // {query, scope, status: "loading" | "done" | "error", error,
  //  results: {tracks, artists, albums}}
  search: null,
  setSearch: (search) => set({ search }),
  setFavoriteArtistIds: (ids) => set({ favoriteArtistIds: new Set(ids) }),
  fetchFavoriteArtists: (baseURL) => {
    fetch(`${baseURL}/mowecl/tidal_favorite_artists`)
      .then((r) => r.json())
      .then((data) => {
        set({ favoriteArtistIds: new Set(data.favorite_artist_ids) });
      })
      .catch(() => {});
  },
  tracklistHistory: { can_undo: false, can_redo: false },
  setTracklistHistory: (info) => set({ tracklistHistory: info }),
  fetchTracklistHistory: (baseURL) => {
    fetch(`${baseURL}/mowecl/tracklist_history`)
      .then((r) => r.json())
      .then((data) => set({ tracklistHistory: data }))
      .catch(() => {});
  },
}));

export const useMopidyImage = (uri) => {
  const mopidy = useSelector((state) => state.mopidy.client);
  const baseURL = useMopidyURL();
  // Tagged with the uri it belongs to, so that a stale response (or the
  // previous uri's image) is never returned for the current uri.
  const [image, setImage] = useState(null);

  useEffect(() => {
    if (!mopidy.library || !uri) {
      return;
    }
    let cancelled = false;
    mopidy.library.getImages({ uris: [uri] }).then((response) => {
      if (response && !cancelled) {
        const images = response[uri] || [];
        if (images.length > 0) {
          // uri returned by mopidy local is relative, so we have to take mopidy url into account
          const url = new URL(images[0].uri, baseURL).href;
          setImage({ uri, url });
        } else {
          setImage({ uri, url: null });
        }
      }
    });
    return () => {
      cancelled = true;
    };
  }, [uri, baseURL, mopidy.library]);
  return mopidy.library && uri && image?.uri === uri ? image.url : null;
};

export const useMopidyURL = () => {
  const mopidyHost = useSelector(
    (store) => store.settings.persistant.mopidy_host,
  );
  const mopidyPort = useSelector(
    (store) => store.settings.persistant.mopidy_port,
  );

  return buildMopidyUrl(mopidyHost, mopidyPort);
};
