import { useAppState, useMopidyImage, useMopidyURL } from "@/hooks";
import {
  Card,
  CardMedia,
  Paper,
  Typography,
  CardContent,
  ButtonGroup,
  Button,
  IconButton,
  Tooltip,
} from "@mui/material";

import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ExpandLessIcon from "@mui/icons-material/ExpandLess";
import FavoriteIcon from "@mui/icons-material/Favorite";
import FavoriteBorderIcon from "@mui/icons-material/FavoriteBorder";
import { useEffect, useState } from "react";
import { useSelector } from "react-redux";
import { useShallow } from "zustand/react/shallow";
import { AddToTLButton, PlayNowButton } from "../library/buttons";
import { getLogger } from "@/logger";

const log = getLogger("explore");

const AlbumItem = ({ name, uri }) => {
  const imageUrl = useMopidyImage(uri);
  return (
    <Card sx={{ width: 200 }}>
      <CardMedia component="img" image={imageUrl} />
      <CardContent>
        <Typography>{name}</Typography>
      </CardContent>
      <ButtonGroup
        sx={{ width: "100%", display: "flex", justifyContent: "center" }}
      >
        <PlayNowButton node={{ name, uri }} size="large" />
        <AddToTLButton node={{ name, uri }} size="large" />
      </ButtonGroup>
    </Card>
  );
};

const TrackItem = ({ name, uri }) => {
  const imageUrl = useMopidyImage(uri);
  return (
    <Card
      sx={{
        height: 30,
        display: "flex",
        flexDirection: "row",
        justifyContent: "space-between",
      }}
    >
      <CardMedia component="img" image={imageUrl} sx={{ width: 30 }} />
      <Typography>{name}</Typography>
      <ButtonGroup sx={{ display: "flex", justifyContent: "center" }}>
        <PlayNowButton node={{ name, uri, type: "track" }} size="large" />
        <AddToTLButton node={{ name, uri, type: "track" }} size="large" />
      </ButtonGroup>
    </Card>
  );
};

let makeDescriptionFromMBData = (
  name,
  type,
  begin_area,
  current_area,
  life_span,
) => {
  let result = `${name}, `;

  if ((life_span && life_span.begin) || begin_area) {
    if (type == "Person") {
      result += "born";
    } else {
      result += "formed";
    }
    if (life_span && life_span.begin) {
      result += ` in ${life_span.begin}`;
    }
    if (begin_area) {
      result += ` in ${begin_area}`;
    }
  }
  if (current_area) {
    result += `, based in ${current_area}.`;
  }
  return result;
};
const MusicBrainzInfoSection = ({
  name,
  type,
  begin_area,
  current_area,
  wikipedia_url,
  wikipedia_extract,
  life_span,
}) => {
  if (!wikipedia_url) {
    let result = makeDescriptionFromMBData(
      name,
      type,
      begin_area,
      current_area,
      life_span,
    );
    return <div>{result}</div>;
  }
  return (
    <div>
      {wikipedia_url && (
        <>
          <div style={{ whiteSpace: "pre-wrap" }}>
            {wikipedia_extract}
            <a href={wikipedia_url}>See more on wikipedia</a>
          </div>
        </>
      )}
    </div>
  );
};

export const ExplorePanel = () => {
  const explore = useAppState(useShallow((state) => state.explore));
  const mopidy = useSelector((state) => state.mopidy.client);
  const baseURL = useMopidyURL();

  const [items, setItems] = useState([]);
  // Fetched data is tagged with the uri it belongs to, so that data from a
  // previously explored artist is never shown.
  const [epResult, setEpResult] = useState(null);
  // LastFM disabled: setter unused while the fetch below is commented out.
  // eslint-disable-next-line unused-imports/no-unused-vars
  const [lastFMResult, setLastFMResult] = useState(null);
  const [MBResult, setMBResult] = useState(null);
  const forCurrent = (result) =>
    result && result.uri === explore?.uri ? result.data : null;
  const epItems = forCurrent(epResult) ?? [];
  const lastFMArtistData = forCurrent(lastFMResult);
  const MBArtistData = forCurrent(MBResult);

  const [bioOpen, setBioOpen] = useState(true);
  const [mbOpen, setMbOpen] = useState(true);
  const [albumsOpen, setAlbumsOpen] = useState(true);
  const [epOpen, setEpOpen] = useState(false);
  const [tracksOpen, setTracksOpen] = useState(true);
  const favoriteArtistIds = useAppState((state) => state.favoriteArtistIds);
  const fetchFavoriteArtists = useAppState(
    (state) => state.fetchFavoriteArtists,
  );

  const uri = explore?.uri;
  const name = explore?.name;
  useEffect(() => {
    if (!mopidy.library) {
      return;
    }
    if (!uri) {
      return;
    }
    mopidy.library.browse({ uri }).then(setItems);
    if (uri.startsWith("tidal:")) {
      const url_ep = `${baseURL}/mowecl/tidal_artist_ep_singles?`;
      fetch(url_ep + new URLSearchParams({ artist_uri: uri }).toString()).then(
        (response) => {
          response.json().then((data) => {
            setEpResult({ uri, data });
          });
        },
      );
    }
    // LastFM disabled: the API now requires a pro subscription.
    // const url_lastfm = `${baseURL}/mowecl/get_lastfm_artist_data?`;
    // fetch(
    //   url_lastfm + new URLSearchParams({ artist_name: name }).toString(),
    // ).then((response) => {
    //   response.json().then((data) => {
    //     setLastFMResult({ uri, data });
    //   });
    // });

    const url_mb = `${baseURL}/mowecl/get_musicbrainz_artist_data?`;
    fetch(url_mb + new URLSearchParams({ artist_name: name }).toString()).then(
      (response) => {
        response.json().then((data) => {
          setMBResult({ uri, data });
        });
      },
    );
  }, [uri, name, baseURL, mopidy.library]);

  const isFavorite =
    explore &&
    explore.uri.startsWith("tidal:") &&
    favoriteArtistIds.has(explore.uri.split(":").pop());

  // Not fetching artist image : too often missing anyway
  // const imageUrl = useMopidyImage(exploreUri)
  if (!explore) {
    return <Paper>Nothing here</Paper>;
  }
  const albums = [];
  const tracks = [];
  for (let item of items) {
    if (item.type == "album") {
      albums.push(item);
    } else if (item.type == "track") {
      tracks.push(item);
    } else {
      log.warn(`Ignoring item of unhandled type "${item.type}"`, item);
    }
  }

  const collapseIcon = (open) =>
    open ? (
      <ExpandLessIcon style={{ verticalAlign: "text-bottom" }} />
    ) : (
      <ExpandMoreIcon style={{ verticalAlign: "text-bottom" }} />
    );

  const isTidal = explore.uri.startsWith("tidal:");

  const toggleFavorite = () => {
    const url_fav = `${baseURL}/mowecl/tidal_favorite_artist?`;
    const method = isFavorite ? "DELETE" : "POST";
    const artistId = explore.uri.split(":").pop();
    const newIds = new Set(favoriteArtistIds);
    if (isFavorite) {
      newIds.delete(artistId);
    } else {
      newIds.add(artistId);
    }
    useAppState.getState().setFavoriteArtistIds(newIds);
    fetch(
      url_fav + new URLSearchParams({ artist_uri: explore.uri }).toString(),
      { method },
    ).then(() => {
      fetchFavoriteArtists(baseURL);
    });
  };

  return (
    <Paper sx={{ padding: "30px" }}>
      {/* <img src={imageUrl} style={{maxHeight: "100px"}}/> */}
      <Typography variant="h2">
        {explore.name}
        {isTidal && (
          <IconButton onClick={toggleFavorite} color="primary" sx={{ ml: 1 }}>
            {isFavorite ? <FavoriteIcon /> : <FavoriteBorderIcon />}
          </IconButton>
        )}
      </Typography>
      {lastFMArtistData && (
        <>
          <Typography variant="h4">
            LastFM data
            <Button onClick={() => setBioOpen(!bioOpen)}>
              {collapseIcon(bioOpen)}
            </Button>{" "}
          </Typography>

          {bioOpen && (
            <>
              <Typography variant="h5">
                {lastFMArtistData.listener_count} listeners on{" "}
                <a href={lastFMArtistData.url} target="_blank">
                  Last.FM
                </a>
              </Typography>
              <div
                style={{ whiteSpace: "pre-wrap" }}
                dangerouslySetInnerHTML={{
                  __html: (lastFMArtistData.bio || "")
                    .replace(
                      " User-contributed text is available under the Creative Commons By-SA License; additional terms may apply.",
                      "",
                    )
                    .replace(
                      /\s*<a href="https:\/\/www\.last\.fm\/[^"]*"[^>]*>.*?<\/a>/,
                      "",
                    ),
                }}
              />
              <div>
                <a href={lastFMArtistData.url} target="_blank">
                  Read more on Last.fm
                </a>{" "}
                <Tooltip title="User-contributed text is available under the Creative Commons By-SA License; additional terms may apply.">
                  <Typography
                    component="span"
                    variant="caption"
                    sx={{ cursor: "help", fontStyle: "italic", ml: 1 }}
                  >
                    Creative Commons By-SA License
                  </Typography>
                </Tooltip>
              </div>
            </>
          )}
        </>
      )}
      {MBArtistData && (
        <>
          <Typography variant="h4">
            MusicBrainz data
            <Button onClick={() => setMbOpen(!mbOpen)}>
              {collapseIcon(mbOpen)}
            </Button>{" "}
          </Typography>

          {mbOpen && <MusicBrainzInfoSection {...MBArtistData} />}
        </>
      )}

      <Typography variant="h4">
        Albums
        <Button onClick={() => setAlbumsOpen(!albumsOpen)}>
          {collapseIcon(albumsOpen)}
        </Button>
      </Typography>
      {albumsOpen && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
          {albums.map((album) => (
            <AlbumItem name={album.name} uri={album.uri} key={album.uri} />
          ))}
        </div>
      )}
      {epItems.length > 0 && (
        <>
          <Typography variant="h4">
            EPs & Singles
            <Button onClick={() => setEpOpen(!epOpen)}>
              {collapseIcon(epOpen)}
            </Button>
          </Typography>
          {epOpen && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
              {epItems.map((ep) => (
                <AlbumItem name={ep.name} uri={ep.uri} key={ep.uri} />
              ))}
            </div>
          )}
        </>
      )}
      <Typography variant="h4">
        Top tracks
        <Button onClick={() => setTracksOpen(!tracksOpen)}>
          {collapseIcon(tracksOpen)}
        </Button>
      </Typography>
      {tracksOpen && (
        <div style={{ display: "flex", gap: 5, flexDirection: "column" }}>
          {tracks.map((track) => (
            <TrackItem name={track.name} uri={track.uri} key={track.uri} />
          ))}
        </div>
      )}
    </Paper>
  );
};
