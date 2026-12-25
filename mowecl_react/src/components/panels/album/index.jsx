import { Fragment, useEffect, useState } from "react";
import { useSelector } from "react-redux";
import { useShallow } from "zustand/react/shallow";
import {
  ButtonGroup,
  Card,
  CircularProgress,
  Link,
  Paper,
  Typography,
} from "@mui/material";

import { useAppState, useMopidyImage } from "@/hooks";
import { AddToTLButton, PlayNowButton } from "../library/buttons";

// Missing values sort last; Array.prototype.sort is stable.
const compareOptional = (a, b) => {
  const aMissing = a === undefined || a === null;
  const bMissing = b === undefined || b === null;
  if (aMissing || bMissing) {
    return aMissing - bMissing;
  }
  return a - b;
};

const sortTracks = (tracks) =>
  [...tracks].sort(
    (a, b) =>
      compareOptional(a.disc_no, b.disc_no) ||
      compareOptional(a.track_no, b.track_no),
  );

const formatDuration = (length) => {
  if (length === undefined || length === null) {
    return "";
  }
  const totalSeconds = Math.round(length / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
};

const TrackRow = ({ track }) => (
  <Card
    sx={{
      display: "flex",
      flexDirection: "row",
      alignItems: "center",
      gap: 2,
      paddingLeft: 1,
    }}
  >
    <Typography sx={{ minWidth: 30, textAlign: "right" }}>
      {track.track_no ?? ""}
    </Typography>
    <Typography sx={{ flex: 1, textAlign: "left" }}>{track.name}</Typography>
    <Typography>{formatDuration(track.length)}</Typography>
    <ButtonGroup>
      <PlayNowButton
        node={{ name: track.name, uri: track.uri, type: "track" }}
        size="large"
      />
      <AddToTLButton
        node={{ name: track.name, uri: track.uri, type: "track" }}
        size="large"
      />
    </ButtonGroup>
  </Card>
);

const ArtistLinks = ({ artists }) => {
  const setExplore = useAppState((state) => state.setExplore);
  return artists.map((artist, index) => (
    <Fragment key={artist.uri || artist.name || index}>
      {index > 0 && ", "}
      {artist.uri ? (
        <Link
          component="button"
          variant="inherit"
          onClick={() => setExplore({ uri: artist.uri, name: artist.name })}
          sx={{ verticalAlign: "baseline" }}
        >
          {artist.name}
        </Link>
      ) : (
        artist.name
      )}
    </Fragment>
  ));
};

export const AlbumPanel = () => {
  const album = useAppState(useShallow((state) => state.album));
  const mopidy = useSelector((state) => state.mopidy.client);
  const imageUrl = useMopidyImage(album?.uri);

  // Fetched tracks are tagged with the uri they belong to, so that tracks of
  // a previously opened album are never shown.
  const [result, setResult] = useState(null);

  const uri = album?.uri;
  useEffect(() => {
    if (!mopidy.library || !uri) {
      return;
    }
    mopidy.library
      .lookup({ uris: [uri] })
      .then((res) => setResult({ uri, tracks: sortTracks(res?.[uri] || []) }))
      .catch(() => setResult({ uri, tracks: [] }));
  }, [uri, mopidy.library]);

  if (!album) {
    return <Paper>Nothing here</Paper>;
  }

  const tracks = result && result.uri === album.uri ? result.tracks : null;
  const firstTrack = tracks?.[0];
  const albumData = firstTrack?.album;
  const name = albumData?.name || album.name;
  const year = albumData?.date ? albumData.date.slice(0, 4) : null;
  const artists =
    (albumData?.artists?.length ? albumData.artists : firstTrack?.artists) ||
    [];

  return (
    <Paper sx={{ padding: "30px" }}>
      {imageUrl && (
        <img src={imageUrl} style={{ maxWidth: 200 }} alt={album.name} />
      )}
      <Typography variant="h2">{name}</Typography>
      {(artists.length > 0 || year) && (
        <Typography variant="h5">
          {artists.length > 0 && <ArtistLinks artists={artists} />}
          {artists.length > 0 && year && " · "}
          {year}
        </Typography>
      )}
      <ButtonGroup sx={{ margin: "10px" }}>
        <PlayNowButton node={{ name, uri: album.uri }} size="large" />
        <AddToTLButton node={{ name, uri: album.uri }} size="large" />
      </ButtonGroup>
      {tracks === null ? (
        <div>
          <CircularProgress />
        </div>
      ) : tracks.length === 0 ? (
        <Typography>No tracks found</Typography>
      ) : (
        <div style={{ display: "flex", gap: 5, flexDirection: "column" }}>
          {tracks.map((track, index) => (
            <TrackRow track={track} key={`${track.uri}-${index}`} />
          ))}
        </div>
      )}
    </Paper>
  );
};
