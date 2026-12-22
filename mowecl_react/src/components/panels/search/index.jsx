import { useState } from "react";
import {
  Button,
  Card,
  CardActionArea,
  CardContent,
  CardMedia,
  CircularProgress,
  Paper,
  Typography,
  ButtonGroup,
} from "@mui/material";
import PersonIcon from "@mui/icons-material/Person";

import { useAppState, useMopidyImage } from "@/hooks";
import { AlbumCard } from "@/components/molecules/AlbumCard";
import {
  AddToTLButton,
  PlayNowButton,
} from "@/components/panels/library/buttons";

const PREVIEW_SIZE = { tracks: 10, artists: 6, albums: 6 };

const NOT_FOUND_MESSAGES = {
  tracks: "No song found",
  artists: "No artist found",
  albums: "No album found",
};

const SongRow = ({ track }) => {
  const artistNames = (track.artists || []).map((a) => a.name).join(", ");
  const description = [track.name, artistNames, track.album?.name]
    .filter(Boolean)
    .join(" · ");
  const node = { name: track.name, uri: track.uri, type: "track" };
  return (
    <Card
      sx={{
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "space-between",
        paddingLeft: "10px",
      }}
    >
      <Typography
        sx={{
          textAlign: "left",
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
        title={description}
      >
        {description}
      </Typography>
      <ButtonGroup sx={{ flexShrink: 0 }}>
        <PlayNowButton node={node} size="large" />
        <AddToTLButton node={node} size="large" />
      </ButtonGroup>
    </Card>
  );
};

const ArtistCard = ({ artist }) => {
  const imageUrl = useMopidyImage(artist.uri);
  const setExplore = useAppState((state) => state.setExplore);
  return (
    <Card sx={{ width: 150 }}>
      <CardActionArea
        onClick={() => setExplore({ uri: artist.uri, name: artist.name })}
      >
        {imageUrl ? (
          <CardMedia component="img" image={imageUrl} sx={{ height: 150 }} />
        ) : (
          <PersonIcon sx={{ width: 150, height: 150, opacity: 0.5 }} />
        )}
        <CardContent>
          <Typography>{artist.name}</Typography>
        </CardContent>
      </CardActionArea>
    </Card>
  );
};

const Section = ({ title, items, previewSize, layout, renderItem }) => {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? items : items.slice(0, previewSize);
  const style =
    layout === "rows"
      ? { display: "flex", flexDirection: "column", gap: 5 }
      : { display: "flex", flexWrap: "wrap", gap: 10 };
  return (
    <div style={{ marginBottom: 30 }}>
      <Typography variant="h5" sx={{ marginBottom: "10px" }}>
        {title}
      </Typography>
      <div style={style}>{shown.map(renderItem)}</div>
      {items.length > previewSize && (
        <Button onClick={() => setExpanded(!expanded)} sx={{ marginTop: 1 }}>
          {expanded ? "Show less" : `See more (${items.length})`}
        </Button>
      )}
    </div>
  );
};

const SearchResults = ({ query, results }) => {
  const { tracks = [], artists = [], albums = [] } = results || {};
  const counts = { tracks, artists, albums };
  const notFound = Object.keys(NOT_FOUND_MESSAGES).filter(
    (key) => counts[key].length === 0,
  );

  if (notFound.length === 3) {
    return <Typography>Nothing found for &quot;{query}&quot;</Typography>;
  }

  return (
    <>
      {tracks.length > 0 && (
        <Section
          title="Songs"
          items={tracks}
          previewSize={PREVIEW_SIZE.tracks}
          layout="rows"
          renderItem={(track) => <SongRow track={track} key={track.uri} />}
        />
      )}
      {artists.length > 0 && (
        <Section
          title="Artists"
          items={artists}
          previewSize={PREVIEW_SIZE.artists}
          renderItem={(artist) => (
            <ArtistCard artist={artist} key={artist.uri} />
          )}
        />
      )}
      {albums.length > 0 && (
        <Section
          title="Albums"
          items={albums}
          previewSize={PREVIEW_SIZE.albums}
          renderItem={(album) => (
            <AlbumCard name={album.name} uri={album.uri} key={album.uri} />
          )}
        />
      )}
      {notFound.length > 0 && (
        <Typography variant="caption" component="div">
          {notFound.map((key) => NOT_FOUND_MESSAGES[key]).join(" · ")}
        </Typography>
      )}
    </>
  );
};

export const SearchPanel = () => {
  const search = useAppState((state) => state.search);

  if (!search) {
    return (
      <Paper sx={{ padding: "30px" }}>
        <Typography>No search yet</Typography>
      </Paper>
    );
  }

  const { query, scope, status, error, results } = search;
  return (
    <Paper sx={{ padding: "30px" }}>
      <Typography variant="h4" sx={{ marginBottom: "20px" }}>
        Search: &quot;{query}&quot; ({scope})
      </Typography>
      {status === "loading" && <CircularProgress />}
      {status === "error" && (
        <Typography color="error">Search failed: {error}</Typography>
      )}
      {status === "done" && (
        // key resets the sections' expanded state on each new search
        <SearchResults
          key={`${query}/${scope}`}
          query={query}
          results={results}
        />
      )}
    </Paper>
  );
};
