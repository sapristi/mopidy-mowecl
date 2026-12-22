import { memo } from "react";
import { useSelector, useDispatch } from "react-redux";

import styled from "@emotion/styled";
import Color from "color";

import List from "@mui/material/List";
import ListItemText from "@mui/material/ListItemText";
import Button from "@mui/material/Button";
import Typography from "@mui/material/Typography";

import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
import ExpandLessIcon from "@mui/icons-material/ExpandLess";

import { match } from "@/utils";

import { ChildrenSideBar } from "./ChildrenSideBar";
import { DefaultButtons, PLButtons, BMButtons } from "./buttons";
import { isLeaf, toggleNode } from "./functions";
import { TrackWithDuration } from "@/components/molecules/track";
import { useMopidyURL } from "@/hooks";

const getButtons = (node) => {
  return match(node)
    .on(
      (node) => node.path && node.path.length === 1,
      () => null,
    )
    .on(
      (node) => node.uri.startsWith("bookmark:"),
      () => <BMButtons node={node} />,
    )
    .on(
      (node) => node.type === "playlist" && node.path[0] === "playlist:",
      () => <PLButtons node={node} />,
    )
    .otherwise(() => <DefaultButtons node={node} />);
};

const getChildrenNb = (node) => {
  if (isLeaf(node)) return "";
  if (Array.isArray(node.children)) return `(${node.children.length})`;
  return "(?)";
};

const LibLine = styled.div`
  display: flex;
  flex-direction: row;
  justify-content: space-between;
  padding-left: 3px;
  box-sizing: border-box;
  border: 2px solid rgba(0, 0, 0, 0);
  border-radius: 5px;
  &:hover {
    border: 2px solid ${(props) => Color(props.color).alpha(0.5).string()};
  }
`;

const NodeLeavesLi = styled.li`
padding-top: 0,
padding-bottom: 0,
display: flex,
flexDirection: column',
padding-left: 10px,
margin-left: 0,
margin-right: auto,
text-align: left,
`;

const ChildrenPanel = ({ node, depth }) => {
  return (
    <List style={{ width: "100%" }}>
      {node.children.map((child, i) => (
        // some tracks may appear multiple times in playlists, so key
        // must take that into account
        <NodeLeaves
          key={`${child.uri} - ${i}`}
          node={child}
          depth={depth + 1}
        />
      ))}
    </List>
  );
};

const NodeText = ({ node, rootElem, dispatch, mopidy, baseURL }) => {
  if (isLeaf(node)) {
    const text = node.length ? (
      <TrackWithDuration track={node} />
    ) : (
      <Typography style={{ wordBreak: "break-word", textAlign: "left" }}>
        {node.name}
      </Typography>
    );
    return text;
  } else {
    const icon = node.expanded ? (
      <ExpandLessIcon style={{ verticalAlign: "text-bottom" }} />
    ) : (
      <ExpandMoreIcon style={{ verticalAlign: "text-bottom" }} />
    );

    return (
      <Button
        onClick={() => toggleNode(node, dispatch, mopidy, baseURL)}
        style={{
          padding: 0,
          width: "100%",
          justifyContent: "left",
          textAlign: "left",
        }}
        variant="text"
      >
        <Typography
          style={rootElem ? { fontWeight: 500 } : { wordBreak: "break-word" }}
        >
          {node.name} {getChildrenNb(node)}
          {icon}
        </Typography>
      </Button>
    );
  }
};

export const NodeLeaves = memo(({ node, depth }) => {
  // console.log("Rendering node", node.uri)
  const dispatch = useDispatch();
  const mopidy = useSelector((state) => state.mopidy.client);
  const colors = useSelector((state) => state.settings.persistant.colors);
  const baseURL = useMopidyURL();
  // if (isLeaf(node)) console.log(node)

  if (!node) return null;

  return (
    <NodeLeavesLi>
      <LibLine>
        <ListItemText>
          <NodeText
            node={node}
            rootElem={depth === 0}
            dispatch={dispatch}
            mopidy={mopidy}
            baseURL={baseURL}
          />
        </ListItemText>
        {getButtons(node)}
      </LibLine>
      <div>
        {node.expanded && node.children && (
          <div style={{ display: "flex", flexDirection: "row" }}>
            <ChildrenSideBar
              callback={() => toggleNode(node, dispatch, mopidy, baseURL)}
              color={colors.primary}
            />
            <ChildrenPanel
              node={node}
              mopidy={mopidy}
              depth={depth}
              dispatch={dispatch}
            />
          </div>
        )}
      </div>
    </NodeLeavesLi>
  );
});
