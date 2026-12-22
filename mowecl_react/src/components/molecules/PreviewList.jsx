import { useState } from "react";
import { Button } from "@mui/material";

// Shows the first `previewSize` items, with a "See more (N)" / "Show less"
// button when there are more. layout: "rows" (column) or default (wrap).
export const PreviewList = ({ items, previewSize, layout, renderItem }) => {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? items : items.slice(0, previewSize);
  const style =
    layout === "rows"
      ? { display: "flex", flexDirection: "column", gap: 5 }
      : { display: "flex", flexWrap: "wrap", gap: 10 };
  return (
    <>
      <div style={style}>{shown.map(renderItem)}</div>
      {items.length > previewSize && (
        <Button onClick={() => setExpanded(!expanded)} sx={{ marginTop: 1 }}>
          {expanded ? "Show less" : `See more (${items.length})`}
        </Button>
      )}
    </>
  );
};
