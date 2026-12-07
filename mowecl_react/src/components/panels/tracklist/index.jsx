import { memo, useRef } from "react";
import { useSelector } from "react-redux";
import { ReactSortable } from "react-sortablejs";

import ButtonGroup from "@mui/material/ButtonGroup";
import Button from "@mui/material/Button";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import AudiotrackIcon from "@mui/icons-material/Audiotrack";
import ClearAllIcon from "@mui/icons-material/ClearAll";
import SyncIcon from "@mui/icons-material/Sync";
import { mdiBookmarkMusicOutline } from "@mdi/js";
import BookmarkBorderIcon from "@mui/icons-material/BookmarkBorder";
import AddIcon from "@mui/icons-material/Add";
import MoreVertIcon from "@mui/icons-material/MoreVert";
import UndoIcon from "@mui/icons-material/Undo";
import RedoIcon from "@mui/icons-material/Redo";

import Tooltip from "@mui/material/Tooltip";
import Chip from "@mui/material/Chip";
import Paper from "@mui/material/Paper";
import Icon from "@mdi/react";

import List from "@mui/material/List";
import ListItem from "@mui/material/ListItem";
import ListItemIcon from "@mui/material/ListItemIcon";
import ListItemText from "@mui/material/ListItemText";

import equal from "fast-deep-equal";

import { AddUriMenu } from "./add_uri_menu";
import { SaveMenu, usePlaylistSaveMenuStore } from "./save_menu";

import Color from "color";
import styled from "@emotion/styled";

import { TracklistItemMenu } from "@/components/panels/tracklist/track_menu";
import { GIcon } from "@/components/molecules";
import { useMenuAnchor, useAppState, useMopidyURL } from "@/hooks";
import { TrackWithDuration } from "@/components/molecules/track";
import { getLogger } from "@/logger";

const log = getLogger("tracklist");

const tracklistSwap = (e, mopidy) => {
  // console.log(e)
  mopidy.tracklist.move({
    start: e.oldIndex,
    end: e.oldIndex,
    to_position: e.newIndex,
  });
};

const TracklistItemContainer = styled(ListItem)`
  padding: 0;
  box-sizing: border-box;
  border: 2px solid rgba(0, 0, 0, 0);
  border-radius: 5px;
  &:hover {
    border: 2px solid ${(props) => Color(props.color).alpha(0.5).string()};
  }
  /* line marking where the track being moved came from */
  &.drag-origin-above {
    border-top: 2px solid ${({ theme }) => theme.palette.primary.main};
  }
  &.drag-origin-below {
    border-bottom: 2px solid ${({ theme }) => theme.palette.primary.main};
  }
  /* placeholder showing where the dragged track will be dropped */
  &.sortable-ghost {
    border: 1px solid ${({ theme }) => theme.palette.primary.main};
    background-color: ${({ theme }) =>
      Color(theme.palette.primary.main).alpha(0.15).string()};
    & > *:not(.tracklist-handle) {
      opacity: 0.6;
    }
  }
`;

// While a track is dragged, mark the neighbour of the slot it left (the row
// after it, or the row before it when it was last). The class is set on the
// DOM directly so that the list is not re-rendered during the drag.
const markDragOrigin = (item) => {
  const next = item.nextElementSibling;
  const prev = item.previousElementSibling;
  if (next) {
    next.classList.add("drag-origin-above");
    return { el: next, cls: "drag-origin-above" };
  }
  if (prev) {
    prev.classList.add("drag-origin-below");
    return { el: prev, cls: "drag-origin-below" };
  }
  return null;
};

const TracklistItem = memo(
  ({ item, color, current_tlid, mopidy, sortable }) => {
    const { toggleMenu, menuProps } = useMenuAnchor();

    return (
      <TracklistItemContainer color={color} key={item.tlid}>
        {sortable && (
          <div
            className="tracklist-handle"
            style={{ display: "flex", paddingRight: 2, cursor: "grab" }}
          >
            <GIcon name="drag_handle" />
          </div>
        )}
        {item.tlid === current_tlid ? (
          <AudiotrackIcon fontSize="small" color="primary" />
        ) : (
          ""
        )}
        <ListItemText>
          <TrackWithDuration track={item.track} />
        </ListItemText>
        <ListItemIcon>
          <ButtonGroup>
            <Button onClick={() => mopidy.playback.play({ tlid: item.tlid })}>
              <PlayArrowIcon fontSize="small" />
            </Button>
            <Button
              type="button"
              onClick={toggleMenu}
              color={menuProps.open ? "info" : "default"}
            >
              <MoreVertIcon />
            </Button>
            <TracklistItemMenu item={item} mopidy={mopidy} {...menuProps} />
          </ButtonGroup>
        </ListItemIcon>
      </TracklistItemContainer>
    );
  },
  equal,
);

const TracklistListPanel = () => {
  const mopidy = useSelector((state) => state.mopidy.client);
  const disableDnd = useSelector(
    (state) => state.settings.persistant.generic.disable_dnd,
  );

  const current_tlid = useSelector((state) =>
    state.playback_state.tltrack ? state.playback_state.tltrack.tlid : null,
  );
  const tracklist = useSelector((state) => state.tracklist);
  const dragOrigin = useRef(null);
  const clearDragOrigin = () => {
    if (dragOrigin.current) {
      dragOrigin.current.el.classList.remove(dragOrigin.current.cls);
      dragOrigin.current = null;
    }
  };
  return disableDnd ? (
    <List
      style={{
        overflow: "auto",
        maxHeight: "100%",
        padding: 0,
        paddingLeft: "5px",
      }}
    >
      {tracklist.map((item) => (
        <TracklistItem
          item={item}
          key={item.tlid}
          current_tlid={current_tlid}
          mopidy={mopidy}
        />
      ))}
    </List>
  ) : (
    <ReactSortable
      list={tracklist}
      setList={() => {}}
      tag={List}
      style={{
        overflow: "auto",
        maxHeight: "100%",
        padding: 0,
        paddingLeft: "5px",
      }}
      group={{ name: "tracklist", pull: true, put: ["library"] }}
      onStart={(e) => {
        clearDragOrigin();
        dragOrigin.current = markDragOrigin(e.item);
      }}
      onEnd={(e) => {
        clearDragOrigin();
        tracklistSwap(e, mopidy);
      }}
      handle=".tracklist-handle"
      animation={150}
    >
      {tracklist.map((item) => (
        <TracklistItem
          item={item}
          key={item.tlid}
          current_tlid={current_tlid}
          mopidy={mopidy}
          sortable={true}
        />
      ))}
    </ReactSortable>
  );
};

const TracklistLength = () => {
  const tracklist_length = useSelector((state) => state.tracklist.length);
  return <div>{tracklist_length} tracks</div>;
};

const TracklistInfoPanel = () => {
  const mopidy = useSelector((state) => state.mopidy.client);
  const bookmarksCli = useSelector((state) => state.bookmarks.client);
  const currentBookmark = useSelector(
    (state) => state.bookmarksState.currentBookmark,
  );
  const anchorElRef = useRef(null);
  const setPlSaveMenuState = usePlaylistSaveMenuStore(
    (state) => state.setState,
  );
  const { toggleMenu, menuProps } = useMenuAnchor();
  const { tracklistHistory } = useAppState();
  const baseURL = useMopidyURL();

  const handleRestore = (direction) => {
    fetch(
      `${baseURL}/mowecl/tracklist_history_restore?direction=${direction}`,
      {
        method: "POST",
      },
    )
      .then((r) => r.json())
      .then((data) => useAppState.setState({ tracklistHistory: data }))
      .catch(() => {});
  };

  return (
    <Paper
      style={{
        paddingLeft: "10px",
        display: "flex",
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "space-between",
      }}
    >
      <TracklistLength />
      <ButtonGroup size="small">
        <Tooltip title="Undo tracklist change" followCursor>
          <span>
            <Button
              disabled={!tracklistHistory.can_undo}
              onClick={() => handleRestore("back")}
            >
              <UndoIcon fontSize="small" />
            </Button>
          </span>
        </Tooltip>
        <Tooltip title="Redo tracklist change" followCursor>
          <span>
            <Button
              disabled={!tracklistHistory.can_redo}
              onClick={() => handleRestore("forward")}
            >
              <RedoIcon fontSize="small" />
            </Button>
          </span>
        </Tooltip>
      </ButtonGroup>
      {currentBookmark && (
        <Chip
          icon={<SyncIcon />}
          color="primary"
          onDelete={() => bookmarksCli.stopSync()}
          style={{ float: "left" }}
          label={currentBookmark}
          variant="outlined"
          size="small"
        />
      )}
      <ButtonGroup>
        <Tooltip title="Add uri to tracklist" followCursor>
          <Button onClick={toggleMenu}>
            <AddIcon fontSize="small" />
          </Button>
        </Tooltip>

        <Tooltip title="Clear tracklist" followCursor>
          <Button onClick={() => mopidy.tracklist.clear()}>
            <ClearAllIcon fontSize="small" />
          </Button>
        </Tooltip>
        <Tooltip title="Save as playlist" followCursor>
          <Button
            onClick={() =>
              setPlSaveMenuState({
                uri_scheme: "m3u",
                label: "Playlist",
                anchorEl: anchorElRef.current,
                previousItems: "playlists",
                create_callback: () => {},
              })
            }
            ref={anchorElRef}
          >
            <BookmarkBorderIcon />
          </Button>
        </Tooltip>
        <Tooltip title="Save as bookmark and start syncing" followCursor>
          <Button
            onClick={() =>
              setPlSaveMenuState({
                uri_scheme: "bookmark",
                label: "Bookmark",
                anchorEl: anchorElRef.current,
                previousItems: "bookmarks",
                create_callback: (bookmark) => {
                  log.debug("Starting sync of bookmark", bookmark.uri);
                  bookmarksCli.startSync({ uri: bookmark.uri });
                },
              })
            }
          >
            <Icon path={mdiBookmarkMusicOutline} size={1} />
          </Button>
        </Tooltip>
        <SaveMenu />
        <AddUriMenu anchorEl={anchorElRef} mopidy={mopidy} {...menuProps} />
      </ButtonGroup>
    </Paper>
  );
};

export const TracklistPanel = () => {
  return (
    <Paper style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <TracklistInfoPanel />
      <TracklistListPanel />
    </Paper>
  );
};
